"""Execute the Qwen hardware calls on the scale's open Uno port."""

from contextlib import contextmanager
from time import monotonic, sleep

from .contract import SERVO_OPEN


class UnoError(RuntimeError):
    def __init__(self, message, *, status="failed", response=None):
        super().__init__(message)
        self.status = status
        self.response = response


class LcdError(UnoError):
    """The Uno reported an LCD peripheral error."""


# The loan sketch clears its page queue on lcd_clear and re-probes the LCD.
# Retry only a definite LCD failure. A reset or a lost ACK is not a rejection.
RETRYABLE_LCD = frozenset({
    "ERR LCD_WRITE", "ERR LCD_BUS_LOW", "ERR LCD_I2C_TIMEOUT",
    "ERR LCD_INIT", "ERR LCD_NOT_FOUND",
})


@contextmanager
def record_device_error(call):
    try:
        yield
    except UnoError as error:
        call.update(status=error.status, response=error.response, error=str(error))
        raise
    except Exception as error:
        call.update(status="unconfirmed", error=str(error))
        raise


class UnoTools:
    def __init__(self, device, read_line):
        self.device, self.read_line = device, read_line

    def command(self, command, ack, *, prefix=False):
        self.device.write((command + "\n").encode("utf-8"))
        deadline = monotonic() + 4
        while monotonic() < deadline:
            line = self.read_line()
            if line == ack or (prefix and line.startswith(ack)):
                return line
            if line == "ERR HX711_TIMEOUT":
                continue
            if line.startswith("ERR LCD_"):
                if command.startswith(("lcd ", "lcd_", "page ")):
                    raise LcdError(f"Uno {command!r} 응답 {line}", response=line)
                continue
            if line == "READY":
                raise UnoError(f"Uno {command!r} 처리 중 재시작됐습니다.", status="unconfirmed", response=line)
            if line.startswith("ERR "):
                raise UnoError(f"Uno {command!r} 응답 {line}", response=line)
        raise UnoError(f"Uno {command!r} 응답이 없습니다.", status="no_response")

    def set_leds(self, green, red):
        return self.command(f"led {int(green == 'on')} {int(red == 'on')}", "OK LED")

    def set_lcd(self, line1, line2_pages, *, log=None):
        """Retry a failed display once without replaying the transaction or actuators."""
        for attempt in (1, 2):
            try:
                self.command("lcd_clear", "OK LCD CLEAR")
                for page in line2_pages:
                    self.command("page " + page, "OK PAGE")
                return self.command("lcd " + line1, "OK LCD DISPLAY")
            except LcdError as error:
                if log is not None:
                    log.setdefault("lcd_failures", []).append(error.response)
                if attempt == 2 or error.response not in RETRYABLE_LCD:
                    raise
                sleep(0.15)

    def set_servo(self, angle):
        return self.command(f"servo {angle}", f"OK SERVO {angle}")

    def apply(self, calls, hardware):
        """Update the execution log as the already validated calls run on the Uno port."""
        if len(calls) == 3:
            led_call, lcd_call, _ = calls
            leds, lcd = led_call["arguments"], lcd_call["arguments"]
            with record_device_error(led_call):
                led_call.update(status="acknowledged", return_value=self.set_leds(**leds))
            try:
                with record_device_error(lcd_call):
                    hardware["lcd"] = self.set_lcd(**lcd, log=hardware)
                    hardware["lcd_text"] = lcd
                    lcd_call.update(status="confirmed", return_value=hardware["lcd"])
            except LcdError as error:
                hardware["lcd_error"] = str(error)
            with record_device_error(led_call):
                pins = self.command("status", "LED_PINS ", prefix=True)
                expected = f"LED_PINS R={int(leds['red'] == 'on')} G={int(leds['green'] == 'on')}"
                if pins not in (f"{expected} LCD=0", f"{expected} LCD=1"):
                    raise UnoError(f"Uno LED 상태 확인 실패 ({pins}).", response=pins)
                hardware["led"] = pins
                led_call.update(status="confirmed", pins=pins)

        servo_call = calls[-1]
        with record_device_error(servo_call):
            angle = servo_call["arguments"]["angle"]
            hardware["servo"] = self.set_servo(angle)
            servo_call.update(status="acknowledged", return_value=hardware["servo"],
                              door_state="open" if angle == SERVO_OPEN else "closed")
        return hardware
