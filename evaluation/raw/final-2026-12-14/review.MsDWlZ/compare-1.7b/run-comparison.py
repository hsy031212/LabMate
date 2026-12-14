from argparse import Namespace
import json
from pathlib import Path
import socket
import subprocess
import sys
from threading import Thread
from time import monotonic, sleep
from unittest.mock import patch
from urllib.request import ProxyHandler, build_opener

from agent import rag
from evaluation.final_validation import measure as evaluation
from evaluation.final_validation.offline_socket import LoopbackServer, Relay
from return_demo.references import from_json

root = Path.cwd()
out = Path(sys.argv[1]).resolve()
raw = root / 'evaluation/raw/final-2026-12-13'
unix = root / 'evaluation/raw/field/shoot-1214.dwDf4J/llama.sock'
training = root.parent / 'function_calling_mat/need_files/colab_inputs.zip'
weight_db, captures = raw / 'weight-db.json', raw / 'scale-captures-20261213.json'
plan = json.loads((raw / 'paired-complete/test-plan.json').read_text())
refs = from_json(weight_db)['weight_db']
cases = list(evaluation.scenarios(refs, json.loads(captures.read_text())))
assert len(plan) == len(cases) == 30
for expected, case in zip(plan, cases):
    yolo, scale = case.observed()
    assert (expected['id'], expected['command'], expected['yolo'], expected['scale'],
            expected['before'], expected['other_before'], expected['expected']) == (
        case.key, case.command, yolo, scale, case.before, case.other_before, case.stage_expectations)

opener = build_opener(ProxyHandler({}))

def wait_for_idle():
    end = monotonic() + 45
    while monotonic() < end:
        with opener.open('http://127.0.0.1:5020/api/state', timeout=4) as response:
            s = json.load(response)
        if not s['running'] and s['voice_status'] not in {'recording', 'transcribing'}:
            return
        sleep(.5)
    raise TimeoutError('The live demo is handling a request.')

run_case = evaluation.run_transaction

def when_idle(*args):
    wait_for_idle()
    return run_case(*args)

with LoopbackServer(('127.0.0.1', 0), Relay) as server, (out / 'tegrastats.log').open('w') as log:
    server.daemon_threads = True
    server.peer_family, server.peer_address = (socket.AF_UNIX, socket.SOCK_STREAM), str(unix)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monitor = subprocess.Popen(['tegrastats','--interval','250'], stdout=log, stderr=log)
    start = evaluation.now()
    try:
        wait_for_idle()
        url = f'http://127.0.0.1:{server.server_address[1]}'
        models = rag.request_json(url + '/v1/models', timeout=5)
        chosen = next(row for row in models['data'] if row['id'] == 'labmate-qwen3-1.7b')
        evaluation.dump(out / 'active-preset.json', {'started_at': start, 'model': chosen,
            'server_socket': str(unix), 'physical_app': '5020 remains online; isolated test ledger and simulated Uno',
            'reference_plan': str(raw/'paired-complete/test-plan.json')})
        with patch.object(evaluation, 'run_transaction', when_idle):
            evaluation.measure(Namespace(output=out, weight_db=weight_db, captures=captures,
                training_zip=training, speech_root=root.parent/'LabMate-speech-korean-stt',
                server=url, models=['labmate-qwen3-1.7b'], match=None))
        assert json.loads((out/'test-plan.json').read_text()) == plan
    finally:
        monitor.terminate()
        monitor.wait(timeout=5)
        server.shutdown()
        with (out/'llama.log').open('w') as log:
            subprocess.run(['docker','logs','--since',start,'labmate_final_validation_3091'],
                           stdout=log, stderr=log, check=False)
