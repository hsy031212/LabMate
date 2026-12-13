"""Execute the Qwen hardware calls on the scale's open Uno port."""

from contextlib import suppress
from time import monotonic

from .contract import SERVO_CLOSED, parse_message


class LcdError(RuntimeError):
    """The Uno reported an LCD peripheral error."""


class UnoTools:
    def __init__(self, device, read_line):
        self.device, self.read_line = device, read_line

    def command(self, command, ack):
        self.device.write((command + "\n").encode("ascii"))
        deadline = monotonic() + 4
        while monotonic() < deadline:
            line = self.read_line()
            if line.startswith(ack):
                return line
            if line == "ERR HX711_TIMEOUT":
                continue
            if line.startswith("ERR LCD_"):
                if command.startswith(("lcd ", "lcd_", "page ")):
                    raise LcdError(f"Uno {command!r} 응답 {line}")
                continue
            if line.startswith("ERR ") or line == "READY":
                raise RuntimeError(f"Uno {command!r} 응답 {line}")
        raise RuntimeError(f"Uno {command!r} 응답이 없습니다.")

    def set_leds(self, green, red):
        self.command(f"led {int(green == 'on')} {int(red == 'on')}", "OK LED")

    def set_lcd(self, line1, line2_pages):
        self.command("lcd_clear", "OK LCD CLEAR")
        for page in line2_pages:
            self.command("page " + page, "OK PAGE")
        return self.command("lcd " + line1, "OK LCD DISPLAY")

    def set_servo(self, angle):
        return self.command(f"servo {angle}", f"OK SERVO {angle}")

    def apply(self, output):
        calls = [entry["function"] for entry in parse_message(output)["tool_calls"]]
        if len(calls) == 1:
            return {"servo": self.set_servo(**calls[0]["arguments"])}

        _, leds, lcd, servo = [entry["arguments"] for entry in calls]
        result = {}
        try:
            self.set_leds(**leds)
            try:
                result["lcd"] = self.set_lcd(**lcd)
            except LcdError as error:
                result["lcd_error"] = str(error)
            pins = self.command("status", "LED_PINS ")
            expected = f"LED_PINS R={int(leds['red'] == 'on')} G={int(leds['green'] == 'on')}"
            if pins not in (f"{expected} LCD=0", f"{expected} LCD=1"):
                raise RuntimeError(f"Uno LED 상태 확인 실패 ({pins}).")
            result["led"] = pins
            result["servo"] = self.set_servo(**servo)
            return result
        except (OSError, RuntimeError):
            with suppress(OSError, RuntimeError):
                self.set_servo(SERVO_CLOSED)
            with suppress(OSError, RuntimeError):
                self.set_leds(green="off", red="off")
            raise
