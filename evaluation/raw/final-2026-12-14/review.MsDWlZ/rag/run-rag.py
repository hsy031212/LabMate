from hashlib import sha256
import json
from pathlib import Path
import re
import socket
import sys
from threading import Thread
from time import monotonic
from urllib.request import ProxyHandler, build_opener

from agent import rag
from evaluation.final_validation.offline_socket import LoopbackServer, Relay
from return_demo.fc.requests import rag_answer, weekly_items
from return_demo.references import from_json

root=Path.cwd()
out=Path(sys.argv[1]).resolve()
unix=root/'evaluation/raw/field/shoot-1214.dwDf4J/llama.sock'
opener=build_opener(ProxyHandler({}))
questions=json.loads((out/'questions.json').read_text())
reference_pdfs={file.name:sha256(file.read_bytes()).hexdigest() for file in sorted((root/'documents').glob('*.pdf'))}
(out/'input-pdfs.json').write_text(json.dumps(reference_pdfs,ensure_ascii=False,indent=2)+'\n')

def check_idle():
    with opener.open('http://127.0.0.1:5020/api/state',timeout=4) as reply:
        status=json.load(reply)
    if status['running'] or status['voice_status'] in {'recording','transcribing'}:
        raise RuntimeError('Live app used during the RAG benchmark.')

rows=[]
with LoopbackServer(('127.0.0.1',0),Relay) as server:
    server.daemon_threads=True
    server.peer_family,server.peer_address=(socket.AF_UNIX,socket.SOCK_STREAM),str(unix)
    Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_address[1]}'
    def complete(endpoint, payload):
        start=monotonic()
        try:
            response=rag.request_json(endpoint,payload,timeout=100)
        except RuntimeError as error:
            trace.append({'payload':payload,'error':str(error)})
            raise
        trace.append({'payload':payload,'response':response,'wall_ms':round((monotonic()-start)*1000,3)})
        return response

    try:
        with (out/'answers.jsonl').open('x') as log:
            for case in questions:
                check_idle()
                sources,trace=[],[]
                started=monotonic()
                try:
                    answer=rag_answer(case['question'],url,complete=complete,sources_used=sources)
                    err=None
                except RuntimeError as error:
                    answer=None
                    err=str(error)
                elapsed=round((monotonic()-started)*1000,3)
                literals=case['must_match']
                citation_ids=[int(n) for n in re.findall(r'\[(\d+)\]',answer or '')]
                cited=[sources[i-1] for i in citation_ids if 1<=i<=len(sources)]
                row={**case,'answer':answer,'error':err,'sources':sources,'trace':trace,'wall_ms':elapsed,
                     'literal_checks':[bool(re.search(pattern,answer or '',re.I)) for pattern in literals],
                     'supported_by_cited_text':[any(re.search(pattern,page['text'],re.I) for page in cited) for pattern in literals],
                     'all_citation_numbers_valid':bool(citation_ids) and all(1<=i<=len(sources) for i in citation_ids),
                     'refused_without_inference':not sources and not trace and '찾지 못' in (answer or '')}
                rows.append(row)
                log.write(json.dumps(row,ensure_ascii=False)+'\n')
                log.flush()
                print(case['id'],elapsed,'ms',row['literal_checks'],[p['page'] for p in sources],err or '',flush=True)
        check_idle()
        sources,trace=[],[]
        required={'arduino_uno','usb_cable','breadboard','servo'}
        profile=from_json(root/'return_demo/weight-db.json')['weight_db']
        try:
            returned=weekly_items('11주차 물품 대여할게요',url,set(profile)-{'empty_kit_box'},
                                  complete=complete,sources_used=sources)
            error=None
        except (RuntimeError,ValueError) as exc:
            returned=[]
            error=str(exc)
        count=set(item['item'] for item in returned)
        data={'request':'11주차 물품 대여할게요','source_reference_page':5,'required_components':sorted(required),
              'returned':returned,'documented_components_retained':sorted(required & count),'source_chunks':sources,
              'error':error,'trace':trace}
        (out/'weekly-materials.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
        print('weekly items retained',data['documented_components_retained'],'returned',returned,flush=True)
    finally:
        server.shutdown()
