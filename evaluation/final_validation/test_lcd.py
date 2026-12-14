"""Exercise real receipt handling with scripted Uno replies. No live board or model required."""

from copy import deepcopy
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from flask import Flask

from return_demo import function_calling, live
from return_demo.fc import evaluate
from return_demo.fc.contract import transaction_model_input
from return_demo.fc.device import UnoError, UnoTools
from return_demo.fc.ledger import transaction_history

from .measure import Case, UnoProtocolReplay


class FaultPort(UnoProtocolReplay):
    def __init__(self):
        super().__init__()
        self.faults = []

    def write(self, data):
        super().write(data)
        if self.faults and self.commands[-1].startswith(self.faults[0][0]):
            self.replies[-1] = self.faults.pop(0)[1]


class DisplayTests(TestCase):
    def setUp(self):
        root_dir = TemporaryDirectory()
        self.addCleanup(root_dir.cleanup)
        root = Path(root_dir.name)
        args = SimpleNamespace(
            weight_db=Path(__file__).resolve().parents[2] / "return_demo/weight-db.json",
            transaction_model="labmate-qwen3-loans", transaction_server="http://unused.invalid",
            model="eesob.engine", serial_port=None, mic=None, speech_root=root, loan_db=root / "test.sqlite3",
        )
        with patch.object(live, "TEST_ROOT", root):
            self.demo = function_calling.FunctionCallingDemo(args, object)
        app = Flask("return_demo.function_calling")
        function_calling.configure_function_calling(app, self.demo)
        self.web = app.test_client()
        self.port = FaultPort()
        self.user = evaluate.test_user(1)
        self.demo.scale.use_device = self.port.use
        self.demo.scale.state = lambda: {"connected": True}
        self.operation = uuid4().hex
        pause = patch("return_demo.fc.device.sleep")
        self.sleep = pause.start()
        self.addCleanup(pause.stop)

    def execute(self, command="우노 한 개 대여할게요.", grams=26.35):
        # Use the original short-name field readings and a scripted approval.
        case = Case("uno", command, "borrow", "arduino_uno", 1, ("arduino_uno",), grams,
                    "items_and_weight_match")
        data = self.demo.payload(command, self.user, case.observed())
        output = {"tool_calls": [{"function": call} for call in [
            case.verdict, {"name": "set_leds", "arguments": {"green": "on", "red": "off"}},
            {"name": "set_lcd", "arguments": {"line1": "Loan Approved", "line2_pages": ["Arduino*1"]}},
            {"name": "set_servo", "arguments": {"angle": 90}},
        ]]}
        result = {"operation": self.operation, "ledger_saved": False, "model_input": transaction_model_input(data)}
        self.demo.execute_tools(self.operation, data, self.user, output, result)
        self.demo.result = result
        return result

    def test_check_only_uses_fixed_lcd_commands(self):
        response = self.web.post("/api/lcd-check", json={"line1": "servo 90"})
        self.assertEqual(response.get_json()["ack"], "OK LCD DISPLAY")
        self.assertEqual(self.port.commands, ["lcd_clear", "page LCD Check", "lcd LabMate"])
        self.assertFalse(transaction_history(self.demo.store.path, self.user)["loans"])

    def test_bad_or_busy_checks_never_use_port(self):
        self.demo.running = True
        self.assertEqual(self.web.post("/api/lcd-check", json={}).status_code, 409)
        self.demo.running = False
        self.assertEqual(self.web.post("/api/lcd-check", json={"operation": self.operation}).status_code, 409)
        for state in ({"connected": False}, {"connected": True, "pending": True}):
            self.demo.scale.state = lambda: state
            self.assertEqual(self.web.post("/api/lcd-check", json={}).status_code, 409)
        self.assertEqual(self.port.commands, [])

    def test_write_error_reloads_pages_once(self):
        self.port.faults = [("lcd ", "ERR LCD_WRITE")]
        result = self.execute()
        self.assertEqual(result["model_input"]["user_command"], "아두이노 우노 한 개 대여할게요.")
        self.assertEqual(result["hardware"]["lcd_failures"], ["ERR LCD_WRITE"])
        self.assertEqual(result["hardware"]["lcd"], "OK LCD DISPLAY")
        self.assertNotIn("lcd_error", result["hardware"])
        self.assertEqual(self.port.commands, ["led 1 0"] +
                         ["lcd_clear", "page Arduino*1", "lcd Loan Approved"] * 2 + ["status", "servo 90"])
        self.assertEqual(evaluate.remaining(self.demo.store, self.user), {"arduino_uno": 1})
        self.sleep.assert_called_once_with(0.15)

    def test_bus_low_is_bounded_and_manual_refresh_preserves_receipt(self):
        self.port.faults = [("lcd_clear", "ERR LCD_BUS_LOW")] * 2
        result = self.execute()
        self.assertIn("LCD_BUS_LOW", result["hardware"]["lcd_error"])
        self.assertNotIn("lcd", result["hardware"])
        self.assertEqual(result["execution_results"]["devices"][1]["status"], "failed")
        self.assertEqual(self.port.commands, ["led 1 0", "lcd_clear", "lcd_clear", "status", "servo 90"])
        snapshot = deepcopy(result)
        self.port.commands.clear()
        response = self.web.post("/api/lcd-check", json={"operation": self.operation})
        self.assertEqual(response.get_json()["ack"], "OK LCD DISPLAY")
        self.assertEqual(self.port.commands, ["lcd_clear", "page Arduino*1", "lcd Loan Approved"])
        self.assertEqual(self.demo.result, snapshot)
        self.assertEqual(evaluate.remaining(self.demo.store, self.user), {"arduino_uno": 1})
        self.port.commands.clear()
        self.assertTrue(self.execute()["replayed"])
        self.assertEqual(self.port.commands, [])
        self.assertEqual(len(transaction_history(self.demo.store.path, self.user)["loans"]), 1)

    def test_low_bus_on_check_is_reported(self):
        self.port.faults = [("lcd_clear", "ERR LCD_BUS_LOW")] * 2
        response = self.web.post("/api/lcd-check", json={})
        self.assertEqual(response.status_code, 409)
        self.assertIn("ERR LCD_BUS_LOW", response.get_json()["error"])
        self.assertEqual(self.port.commands, ["lcd_clear", "lcd_clear"])

    def test_short_uno_two_requested_one_seen_never_writes_or_opens(self):
        self.port.faults = [("lcd_clear", "ERR LCD_BUS_LOW")] * 2
        result = self.execute("우노 두 개 대여할게요.", 26.43)
        self.assertEqual(result["model_input"]["user_command"], "아두이노 우노 두 개 대여할게요.")
        self.assertEqual(result["validation_rejection"], "missing_items")
        self.assertFalse(result["ledger_saved"])
        self.assertFalse(transaction_history(self.demo.store.path, self.user)["loans"])
        self.assertEqual(self.port.commands, ["led 0 1", "lcd_clear", "lcd_clear", "status", "servo 0"])

    def test_reset_or_unknown_error_does_not_retry(self):
        for reply in ("READY", "ERR LCD_UNKNOWN", "ERR INVALID_COMMAND"):
            with self.subTest(reply=reply):
                self.port.commands.clear()
                self.port.faults = [("lcd_clear", reply)]
                with self.assertRaises(UnoError):
                    self.port.use(lambda port, read: UnoTools(port, read).set_lcd("LabMate", []))
                self.assertEqual(self.port.commands, ["lcd_clear"])

    def test_timeout_does_not_retry(self):
        with patch("return_demo.fc.device.monotonic", side_effect=count().__next__):
            with self.assertRaises(UnoError) as caught:
                UnoTools(self.port, lambda: "").set_lcd("LabMate", [])
        self.assertEqual(caught.exception.status, "no_response")
        self.assertEqual(self.port.commands, ["lcd_clear"])
