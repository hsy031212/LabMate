from argparse import Namespace
from collections import Counter
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Thread

from evaluation.final_performance.collect_live import collect

root=Path(sys.argv[1])
old, new='a'*32,'b'*32
requests=Counter()
class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*_):
        pass
    def do_GET(self):
        requests[self.path]+=1
        if self.path=='/api/state':
            number=requests[self.path]
            attempt=old if number==1 else new if number>4 else None
            body={'result':{'training_log':f'training/{attempt}.json'} if attempt else None,
                  'camera':'running','detector':'ready','running':attempt is None,'scale':{}}
        elif self.path==f'/api/evidence/{new}':
            body={'attempt_id':new,'result':{'ledger_saved':True}}
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

with ThreadingHTTPServer(('127.0.0.1',0),Fixture) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        collect(Namespace(output=root/'records',url=f'http://127.0.0.1:{server.server_port}',interval=.05,
                          duration=.8,expected_g=None,label='collector-in-flight-regression'))
    finally:
        server.shutdown()
summary=json.loads((root/'records/summary.json').read_text())
assert not requests['/api/evidence/None']
assert requests[f'/api/evidence/{new}']==summary['completed_attempts']==1
assert not summary['read_errors']
(root/'result.json').write_text(json.dumps({'requests':requests,'completed_attempts':1,'read_errors':0},indent=2)+'\n')
print('Read-only collector regression passed.')
