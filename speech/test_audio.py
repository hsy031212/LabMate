from os import write
import unittest
from unittest.mock import patch

from . import SpeechError
from .__main__ import STOP_TAIL_SECONDS, record_ptt
from .audio import CAPTURE_START_TIMEOUT, Recorder


class RecorderReadinessTests(unittest.TestCase):
    def test_start_waits_for_first_pcm_frame_and_preserves_it(self):
        recorder = Recorder()
        first_frame = b"\x01\x00"
        with patch("speech.audio.subprocess.Popen") as popen, patch("speech.audio.sleep") as wait:
            process = popen.return_value
            process.poll.return_value = None
            process.returncode = -15
            process.communicate.return_value = (None, b"")

            def deliver_frame(_):
                write(popen.call_args.kwargs["stdout"].fileno(), first_frame)

            wait.side_effect = deliver_frame
            recorder.start()
            wait.assert_called_once()
            self.assertEqual(recorder.stop(), first_frame)

    def test_device_error_before_readiness_releases_capture(self):
        recorder = Recorder()
        with patch("speech.audio.subprocess.Popen") as popen:
            process = popen.return_value
            process.poll.return_value = 1
            process.communicate.return_value = (None, b"device busy")
            with self.assertRaisesRegex(SpeechError, "device busy"):
                recorder.start()
            self.assertFalse(recorder.recording)
            self.assertTrue(popen.call_args.kwargs["stdout"].closed)

    def test_readiness_timeout_stops_child_and_releases_capture(self):
        recorder = Recorder()
        with patch("speech.audio.subprocess.Popen") as popen, patch(
            "speech.audio.monotonic", side_effect=[0, CAPTURE_START_TIMEOUT]
        ):
            process = popen.return_value
            process.poll.return_value = None
            with self.assertRaisesRegex(SpeechError, "입력 대기 시간"):
                recorder.start()
            process.kill.assert_called_once()
            process.wait.assert_called_once()
            self.assertFalse(recorder.recording)
            self.assertTrue(popen.call_args.kwargs["stdout"].closed)


class PushToTalkTimingTests(unittest.TestCase):
    def test_enter_keeps_tail_before_stopping(self):
        with (
            patch("speech.__main__.Recorder") as build,
            patch("speech.__main__.sys.stdin.isatty", return_value=True),
            patch("builtins.input"),
            patch("speech.__main__.select", return_value=([True], [], [])),
            patch("speech.__main__.monotonic", return_value=0),
            patch("speech.__main__.sleep") as wait,
            patch("speech.__main__.print"),
        ):
            recorder = build.return_value
            recorder.stop.return_value = b"\x01\x00"

            def capture_tail(seconds):
                self.assertEqual(seconds, STOP_TAIL_SECONDS)
                recorder.stop.assert_not_called()

            wait.side_effect = capture_tail
            self.assertEqual(record_ptt("default", 1), b"\x01\x00")
            wait.assert_called_once()
            recorder.stop.assert_called_once()

    def test_capture_limit_stops_without_waiting_for_enter(self):
        with (
            patch("speech.__main__.Recorder") as build,
            patch("speech.__main__.sys.stdin.isatty", return_value=True),
            patch("builtins.input"),
            patch("speech.__main__.monotonic", side_effect=[0, 1]),
            patch("speech.__main__.sleep") as wait,
            patch("speech.__main__.select") as poll_input,
            patch("speech.__main__.print"),
        ):
            record_ptt("default", 1)
            wait.assert_not_called()
            poll_input.assert_not_called()
            build.return_value.stop.assert_called_once()
