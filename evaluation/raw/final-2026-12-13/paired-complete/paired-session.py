"""Run the matched Jetson comparison in a systemd job with presentation recovery."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from datetime import datetime
from urllib.request import urlopen
from zoneinfo import ZoneInfo

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
EVIDENCE = OUT.parent
DEMO = ROOT.parent / "LabMate-final-demo"
APP = "labmate-presentation.service"
BROWSER = "labmate-presentation-browser.service"
SEOUL = ZoneInfo("Asia/Seoul")


def now():
    return datetime.now(SEOUL).isoformat(timespec="milliseconds")


def systemctl(*args, check=True):
    return subprocess.run(["systemctl", "--user", *args], check=check, text=True, capture_output=True)


def app_state():
    with urlopen("http://127.0.0.1:5020/api/state", timeout=3) as response:
        state = json.load(response)
    return {name: state.get(name) for name in ("running", "camera", "detector", "voice_status", "selected_model")}


def unit_snapshot(unit):
    names = ("LoadState", "ActiveState", "MainPID", "WorkingDirectory", "Restart", "RestartUSec", "OOMScoreAdjust")
    props = dict(line.split("=", 1) for line in systemctl("show", unit, "--property=" + ",".join(names)).stdout.splitlines())
    if props["ActiveState"] == "active":
        argv = (Path("/proc") / props["MainPID"] / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
        props["argv"] = list(map(os.fsdecode, argv))
        if unit == BROWSER:
            props["argv"] = ["/usr/bin/chromium-browser", *(arg for arg in props["argv"][1:]
                             if arg not in ("--enable-pinch", "--enable-crashpad"))]
    return props


def restore(unit, before):
    status = systemctl("show", unit, "-p", "LoadState", "--value", check=False)
    if status.stdout.strip() == "loaded":
        systemctl("start", unit)
    else:
        subprocess.run([
            "systemd-run", "--user", "--unit=" + unit, "--working-directory=" + before["WorkingDirectory"],
            "--property=Restart=" + before["Restart"], "--property=RestartSec=" + before["RestartUSec"],
            "--property=OOMScoreAdjust=" + before["OOMScoreAdjust"], *before["argv"],
        ], check=True)


def sample(log, started):
    path = OUT / "container-network.txt"
    pids = subprocess.check_output(("ps", "-eo", "pid=,ppid=,comm="), text=True).splitlines()
    router = path.read_text().splitlines()[0].split()[-1] if path.exists() and path.stat().st_size else None
    if not router:
        return
    workers = []
    for line in pids:
        pid, parent, command = line.split(maxsplit=2)
        if parent != router or command != "llama-server":
            continue
        proc = Path("/proc") / pid
        try:
            argv = (proc / "cmdline").read_bytes().decode().split("\0")
            if "--alias" not in argv:
                continue
            values = {}
            for entry in (proc / "status").read_text().splitlines():
                field, _, number = entry.partition(":")
                if field in ("VmRSS", "VmHWM", "RssAnon", "RssFile"):
                    values[field + "_KiB"] = int(number.split()[0])
            workers.append(dict(pid=int(pid), model=argv[argv.index("--alias") + 1], **values))
        except (OSError, ValueError):
            pass
    log.write(json.dumps(dict(at=now(), started_at=started, workers=workers)) + "\n")
    log.flush()


def main():
    started = now()
    initial = {unit: unit_snapshot(unit) for unit in (APP, BROWSER)}
    if initial[APP]["ActiveState"] == "active":
        state = app_state()
        if state["running"] or state["voice_status"] in ("recording", "transcribing"):
            raise RuntimeError("The presentation app is processing a request.")
    else:
        state = None
    (OUT / "presentation-before.json").write_text(json.dumps(dict(at=started, units=initial, app=state), indent=2) + "\n")
    stopped = []
    process = None
    try:
        for unit in (BROWSER, APP):
            if initial[unit]["ActiveState"] == "active":
                stopped.append(unit)
                systemctl("stop", unit)
        (OUT / "memory-before-models.txt").write_text(subprocess.check_output(("free", "-m"), text=True))
        with (OUT / "process-memory.jsonl").open("w") as log:
            process = subprocess.Popen([
                "bash", str(ROOT / "evaluation/final_validation/run_offline.sh"), str(OUT),
                "--weight-db", str(EVIDENCE / "weight-db.json"),
                "--captures", str(EVIDENCE / "scale-captures-20261213.json"),
                "--training-zip", str(ROOT.parent / "function_calling_mat/need_files/colab_inputs.zip"),
                "--speech-root", str(ROOT.parent / "LabMate-speech-korean-stt"),
                "--models", "labmate-qwen3-base", "labmate-qwen3-loans",
            ], env={**os.environ, "LABMATE_EVAL_LIVE": "0"})
            while True:
                try:
                    return process.wait(timeout=.5)
                except subprocess.TimeoutExpired:
                    sample(log, started)
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            process.wait(timeout=30)
        restored = {}
        for unit in reversed(stopped):
            try:
                restore(unit, initial[unit])
                restored[unit] = systemctl("is-active", unit, check=False).stdout.strip()
            except subprocess.CalledProcessError as error:
                restored[unit] = (error.stderr or str(error)).strip()
        (OUT / "presentation-restored.json").write_text(json.dumps(dict(at=now(), units=restored), indent=2) + "\n")


def interrupted(*_):
    raise KeyboardInterrupt


signal.signal(signal.SIGTERM, interrupted)
sys.exit(main())
