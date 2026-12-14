"""Regression tests for execution evidence and the 5020 text-only response."""

import json
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from flask import Flask

from return_demo import function_calling, live
from return_demo.fc import client, evaluate
from return_demo.fc.approval import rejected_approval
from return_demo.fc.contract import transaction_model_input
from return_demo.fc.ledger import transaction_history

from .measure import Case, UnoProtocolReplay


class GuidanceFlowTests(TestCase):
    command = "서보모터 2개 반납할게요."

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        args = SimpleNamespace(
            weight_db=Path(__file__).resolve().parents[2] / "return_demo/weight-db.json",
            transaction_model="labmate-qwen3-loans", transaction_server="http://model.test",
            model="eesob.engine", serial_port=None, mic=None, speech_root=root, loan_db=root / "loans.sqlite3",
        )
        with patch.object(live, "TEST_ROOT", root):
            self.demo = function_calling.FunctionCallingDemo(args, object)
        app = Flask("return_demo.function_calling")
        function_calling.configure_function_calling(app, self.demo)
        self.browser = app.test_client()
        self.user = evaluate.test_user(1)

    def execute(self, *, before=2, weight_rejected=False, servo_reply=None, door_only=False, command=None,
                answer=None, failure=None, detections=("servo", "servo"), grams=22.1):
        command = "문 닫아줘" if door_only else command or self.command
        item = detections[0]
        reason = "weight_mismatch" if weight_rejected else "items_weight_and_loan_match"
        case = Case("return", command, "return", item, 2, detections,
                    100 if weight_rejected else grams, reason, before=before)
        evaluate.seed(self.demo.store, self.user, item, before)
        expected = case.stage_expectations
        calls = [
            expected["verdict"], {"name": "set_leds", "arguments": expected["leds"]},
            {"name": "set_lcd", "arguments": {"line1": expected["lcd_line1"],
                                             "line2_pages": ["Servo*2"] if case.approved else []}},
            {"name": "set_servo", "arguments": expected["servo"]},
        ]
        if door_only:
            calls = [{"name": "set_servo", "arguments": {"angle": 0}}]
        replies = "".join(f"<tool_call>{json.dumps(call)}</tool_call>" for call in calls)
        first = {"choices": [{"message": {"content": replies}, "finish_reason": "stop"}]}
        serial = UnoProtocolReplay()
        observed = []

        def use_device(operation):
            def read_line():
                line = serial.replies.popleft() if serial.replies else ""
                return servo_reply if servo_reply is not None and line.startswith("OK SERVO ") else line

            return operation(serial, read_line)

        def complete_guidance(url, body, *, timeout):
            self.assertEqual(url, "http://model.test/v1/chat/completions")
            self.assertEqual(body["model"], self.demo.selected_model)
            self.assertFalse({"tools", "tool_choice", "response_format"} & body.keys())
            payload, _ = json.JSONDecoder().raw_decode(body["messages"][-1]["content"])
            self.assertEqual(payload["user_command"], command)
            self.assertEqual([entry["function"] for entry in payload["tool_calls"]], calls)
            observed.append((payload["execution_results"], serial.commands.copy()))
            if failure:
                raise failure
            return {"choices": [{"message": {"content": answer}, "finish_reason": "stop"}]}

        with (
            patch.object(client, "complete_tool_calls", return_value=first) as first_call,
            patch.object(client.rag, "request_json", side_effect=complete_guidance) as text_call,
            patch.object(self.demo, "live_inputs", return_value=case.observed()),
            patch.object(self.demo.scale, "state", return_value={"connected": True}),
            patch.object(self.demo.scale, "use_device", side_effect=use_device),
            patch("return_demo.fc.device.monotonic", side_effect=count().__next__),
        ):
            operation = uuid4().hex
            response = self.browser.post("/api/execute", json={**self.user, "user_command": command,
                                                             "operation": operation})
            self.assertEqual(response.status_code, 202)
            deadline = monotonic() + 5
            while monotonic() < deadline:
                state = self.browser.get("/api/state").get_json()
                if not state["running"] and state["result"]:
                    break
                sleep(.01)
            else:
                self.fail("The 5020 request did not finish.")
            self.assertEqual(first_call.call_count, 1)
            self.assertEqual(text_call.call_count, 1)

        result = state["result"]
        self.assertEqual(result["operation"], operation)
        self.assertEqual(observed, [(result["execution_results"], serial.commands)])
        log_id = Path(result["training_log"]).stem
        record = self.browser.get(f"/api/evidence/{log_id}").get_json()
        self.assertEqual(record["result"]["execution_results"], result["execution_results"])
        stage = "close_door" if door_only else "decision"
        self.assertEqual([event["stage"] for event in record["model_calls"]], [stage, "guidance"])
        returns = transaction_history(self.demo.store.path, self.user)["loan_returns"]
        return result, serial.commands, returns

    def test_matching_90_ack_is_reported_as_open(self):
        text = "서보모터 2개 반납이 완료됐습니다. 대여함 문이 열렸습니다."
        result, commands, returns = self.execute(answer=text)
        servo = result["execution_results"]["devices"][-1]
        self.assertEqual(servo["return_value"], "OK SERVO 90")
        self.assertEqual(servo["door_state"], "open")
        self.assertEqual(result["answer"], text)
        self.assertEqual([row["quantity"] for row in returns], [2])
        self.assertEqual(commands.count("servo 90"), 1)

    def test_matching_0_ack_is_reported_as_closed_for_a_door_only_request(self):
        text = "대여함 문을 닫았습니다."
        result, commands, returns = self.execute(before=0, door_only=True, answer=text)
        execution = result["execution_results"]
        self.assertIsNone(execution["transaction"])
        self.assertEqual(execution["devices"][0]["return_value"], "OK SERVO 0")
        self.assertEqual(execution["devices"][0]["door_state"], "closed")
        self.assertEqual(result["answer"], text)
        self.assertEqual(commands, ["servo 0"])
        self.assertFalse(returns)

    def test_displayed_guidance_is_the_model_text_after_a_mismatched_ack(self):
        text = "서보모터 2개 반납이 완료됐습니다. 응답이 없어 문이 열렸는지는 확인하지 못했습니다."
        result, commands, returns = self.execute(servo_reply="OK SERVO 0", answer=text)
        transaction, devices = (result["execution_results"][key] for key in ("transaction", "devices"))
        self.assertEqual(transaction["status"], "committed")
        self.assertEqual([call["status"] for call in devices], ["confirmed", "confirmed", "no_response"])
        self.assertIsNone(devices[-1]["return_value"])
        self.assertEqual(devices[-1]["door_state"], "unknown")
        self.assertEqual(result["answer"], text)
        self.assertEqual([row["quantity"] for row in returns], [2])
        self.assertEqual(commands.count("servo 90"), 1)

    def test_weight_rejection_is_logged_without_a_ledger_change(self):
        text = "실측 무게가 맞지 않아 반납이 거부됐습니다. 대여함 문은 닫혔습니다."
        result, commands, returns = self.execute(weight_rejected=True, answer=text)
        transaction = result["execution_results"]["transaction"]
        self.assertEqual(transaction["return_value"], {"reason": "weight_mismatch"})
        self.assertEqual(result["answer"], text)
        self.assertEqual(commands[-1], "servo 0")
        self.assertFalse(returns)

    def test_apparent_approval_with_missing_units_closes_door_and_preserves_ledger(self):
        answer = "물품 수량이 부족해 반납이 거부됐습니다. 대여함 문이 닫혔습니다."
        result, commands, returns = self.execute(detections=("servo",), grams=11.05, answer=answer)
        transaction = result["execution_results"]["transaction"]
        self.assertEqual(result["model_output"]["tool_calls"][0]["function"]["name"], "transaction_success")
        self.assertEqual(result["validation_rejection"], "missing_items")
        self.assertEqual(transaction["arguments"]["missing_items"], [{"item": "servo", "quantity": 1}])
        self.assertEqual(transaction["status"], "rejected")
        self.assertEqual(result["answer"], answer)
        self.assertEqual(commands, ["led 0 1", "lcd_clear", "lcd Return Denied", "status", "servo 0"])
        self.assertFalse(returns)
        self.assertEqual(evaluate.remaining(self.demo.store, self.user), {"servo": 2})

    def test_apparent_approval_with_excess_weight_closes_door_and_preserves_ledger(self):
        answer = "실측 무게가 맞지 않아 반납이 거부됐습니다. 대여함 문이 닫혔습니다."
        result, commands, returns = self.execute(grams=100, answer=answer)
        transaction = result["execution_results"]["transaction"]
        self.assertEqual(result["model_output"]["tool_calls"][0]["function"]["name"], "transaction_success")
        self.assertEqual(result["validation_rejection"], "weight_mismatch")
        self.assertEqual(transaction["return_value"], {"reason": "weight_mismatch"})
        self.assertEqual(result["answer"], answer)
        self.assertEqual(commands, ["led 0 1", "lcd_clear", "lcd Return Denied", "status", "servo 0"])
        self.assertFalse(returns)
        self.assertEqual(evaluate.remaining(self.demo.store, self.user), {"servo": 2})

    def test_servo_error_response_leaves_the_door_state_unknown(self):
        text = "서보모터 2개 반납이 완료됐습니다. 서보 오류로 문이 열렸는지는 확인하지 못했습니다."
        result, _, _ = self.execute(servo_reply="ERR INVALID_SERVO_ANGLE", answer=text)
        servo = result["execution_results"]["devices"][-1]
        self.assertEqual(servo["status"], "failed")
        self.assertEqual(servo["response"], "ERR INVALID_SERVO_ANGLE")
        self.assertEqual(servo["door_state"], "unknown")
        self.assertEqual(result["answer"], text)

    def test_unconfirmed_guidance_is_hidden_after_a_matching_ack(self):
        result, _, _ = self.execute(answer="서보모터 2개 반납이 완료됐습니다. 문이 열렸는지는 확인하지 못했습니다.")
        self.assertEqual(result["execution_results"]["devices"][-1]["door_state"], "open")
        self.assertIn("guidance_error", result)
        self.assertNotIn("answer", result)

    def test_false_completion_is_hidden_when_the_database_rolls_back(self):
        result, commands, returns = self.execute(
            before=1, answer="서보모터 2개 반납이 완료됐습니다. 문이 열렸습니다.",
        )
        self.assertEqual(result["execution_results"]["transaction"]["status"], "failed")
        self.assertFalse(result["ledger_saved"])
        self.assertEqual(evaluate.remaining(self.demo.store, self.user), {"servo": 1})
        self.assertIn("guidance_error", result)
        self.assertNotIn("answer", result)
        self.assertFalse(commands)
        self.assertFalse(returns)

    def test_guidance_failure_does_not_repeat_a_transaction_or_serial_command(self):
        result, commands, returns = self.execute(failure=RuntimeError("2차 모델 연결 실패"))
        self.assertTrue(result["ledger_saved"])
        self.assertNotIn("answer", result)
        self.assertEqual(result["guidance_error"], "2차 모델 연결 실패")
        self.assertEqual([row["quantity"] for row in returns], [2])
        self.assertEqual(commands, ["led 1 0", "lcd_clear", "page Servo*2", "lcd Return Approved", "status", "servo 90"])

    def test_short_uno_name_is_expanded_only_for_the_model_input(self):
        command = "우노 두 개 반납할게요."
        expanded = "아두이노 우노 두 개 반납할게요."
        result, _, returns = self.execute(
            command=command, detections=("arduino_uno", "arduino_uno"), grams=52.4,
            answer="우노 2개 반납이 완료됐습니다. 문이 열렸습니다.",
        )
        record = self.browser.get(f"/api/evidence/{Path(result['training_log']).stem}").get_json()
        model_message = record["model_calls"][0]["request"]["messages"][-1]["content"]
        self.assertEqual(json.loads(model_message)["user_command"], expanded)
        self.assertEqual(result["model_input"]["user_command"], expanded)
        self.assertEqual(result["user_command"], command)
        self.assertEqual(record["request"]["user_command"], command)
        self.assertEqual([row["quantity"] for row in returns], [2])


class ModelInputTests(TestCase):
    def test_uno_expansion_preserves_the_rest_of_the_request(self):
        for command, expected in (
            ("아두이노 우노 한 개 대여할게요.", "아두이노 우노 한 개 대여할게요."),
            ("우노를 반납할게요.", "아두이노 우노를 반납할게요."),
            ("우노 한 개와 서보 두 개 대여할게요.", "아두이노 우노 한 개와 서보 두 개 대여할게요."),
            ("키우노 한 개 대여할게요.", "키우노 한 개 대여할게요."),
        ):
            with self.subTest(command=command):
                payload = {"user_command": command, "yolo": [], "weight_sensor": {},
                           "weight_db": {}, "RAG_list": [], "loan_db": []}
                self.assertEqual(transaction_model_input(payload)["user_command"], expected)
                self.assertEqual(payload["user_command"], command)


class ApprovalInputTests(TestCase):
    def checked_approval(self, command, item, quantity, grams, *, container=False):
        references = json.loads(
            (Path(__file__).resolve().parents[2] / "return_demo/weight-db.json").read_text()
        )
        detections = [{"name": item}] * quantity
        sensor = {"status": "stable", "grams": grams}
        if container:
            detections.append({"name": "empty_kit_box"})
            sensor["container"] = "empty_kit_box"
        data = {"user_command": command, "yolo": detections, "weight_sensor": sensor, "weight_db": references,
                "RAG_list": [], "loan_db": []}
        model = {"name": "transaction_success", "arguments": {
            "action": "borrow", "processed_items": [{"item": item, "quantity": quantity}],
        }}
        return rejected_approval(data, model)

    def test_combined_breadboard_sizes_and_range(self):
        command = "브레드보드 두 개 대여할게요."
        self.assertIsNone(self.checked_approval(command, "breadboard", 2, 45.58))
        rejection = self.checked_approval(command, "breadboard", 2, 152.77)
        self.assertEqual(rejection[0]["arguments"]["reason"], "weight_mismatch")

    def test_named_breadboard_size_uses_its_own_weight(self):
        command = "작은 브레드보드 한 개 대여할게요."
        self.assertIsNone(self.checked_approval(command, "breadboard", 1, 13.61))
        rejection = self.checked_approval(command, "breadboard", 1, 69.97)
        self.assertEqual(rejection[0]["arguments"]["reason"], "weight_mismatch")

    def test_empty_container_contributes_weight_but_not_item_count(self):
        command = "우노 한 개 대여할게요."
        self.assertIsNone(self.checked_approval(command, "arduino_uno", 1, 197.55, container=True))
        rejection = self.checked_approval(command, "arduino_uno", 1, 26.2, container=True)
        self.assertEqual(rejection[0]["arguments"]["reason"], "weight_mismatch")
