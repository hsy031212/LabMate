import csv
from datetime import datetime, timedelta
from itertools import groupby
import json
from pathlib import Path
import sqlite3
from statistics import mean
import sys
from zoneinfo import ZoneInfo

from evaluation.final_performance.collect_live import TELEMETRY

root=Path(sys.argv[1])
db=Path('evaluation/raw/field/shoot-1214.dwDf4J/test-loans.sqlite3').resolve()
zone=ZoneInfo('Asia/Seoul')
with (root/'live/state.csv').open() as source:
    states=[row for row in csv.DictReader(source) if not row['error']]
with (root/'live/attempts.csv').open() as source:
    attempts=list(csv.DictReader(source))
with (root/'video/frame-times.csv').open() as source:
    video=[row for row in csv.DictReader(source) if not row['error']]
times=[datetime.fromisoformat(row['captured_at_kst']) for row in video]
starts=[datetime.fromisoformat(next(rows)['sampled_at']) for state,rows in groupby(states,key=lambda r:r['voice_status']) if state=='transcribing']
main=(
    ('음성 정상 대여','09:13:45','borrow',True,1,0,1,'transaction_success','OK SERVO 90'),
    ('음성 빈 상판 거절','09:14:53','borrow',False,0,1,1,'transaction_failure','OK SERVO 0'),
    ('음성 정상 반납','09:15:27','return',True,1,1,0,'transaction_success','OK SERVO 90'),
)

def at_stamp(value):
    return datetime.fromisoformat(value)

def offset(when):
    index=min(range(len(times)),key=lambda x: abs((times[x]-when).total_seconds()))
    assert abs((times[index]-when).total_seconds())<.5
    return round(int(video[index]['video_frame_zero_based'])/12,2)

def balance(json_text):
    return sum(item['quantity'] for holding in json.loads(json_text) for item in holding['items']
               if item['item']=='arduino_uno')

evidence=[]
intervals=[]
with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as connection:
    for label, started, action, stored, count, before, after, decision, servo in main:
        row=next(row for row in attempts if f'T{started}' in row['started_at'] and row['source']=='C270 마이크')
        record=json.loads((root/'live/attempts'/f"{row['attempt_id']}.json").read_text())
        result=record['result']
        operation=result['operation']
        receipt=connection.execute('SELECT operation,result FROM labmate_fc_transactions WHERE tx_id=?',(operation,)).fetchone()
        stage=row['action']
        detected=[box['name'] for box in record['inspection']['yolo']]
        assert stage==action and detected==['arduino_uno']*count
        assert row['verdict']==decision and bool(receipt)==stored and row['saved']==str(stored)
        assert balance(row['loans_before'])==before and balance(row['loans_after'])==after
        assert row['device_servo']==servo and not result.get('error')
        if receipt:
            signature=json.loads(receipt[0])
            assert signature['user']['student_id']=='2026990004'
        started_at,finished,observed=map(at_stamp,(row['started_at'],row['finished_at'],row['observed_at']))
        began=max(stamp for stamp in starts if stamp<=started_at)
        assert 0 <= (started_at-began).total_seconds() < 12
        intervals.append((began,finished))
        hardware=result['hardware']
        evidence.append({'case':label,'started_at':row['started_at'],'finished_at':row['finished_at'],
                        'observed_result_at':row['observed_at'],'transcribing_observed_at':began.isoformat(),
                        'attempt_id':row['attempt_id'],'command':result['user_command'],'decision':row['verdict'],'reason':row['reason'],
                        'receipt':stored,'uno_before':before,'uno_after':after,'detected':detected,'grams':float(row['grams']),
                        'audio_ms':int(row['audio_ms']),'decode_ms':int(row['stt_decode_ms']),
                        'audio_stop_to_transcript_ms':int(row['stt_after_recording_ms']),
                        'transcript_dispatch_to_app_result_ms':int(row['app_ms']),
                        'transcribing_observed_to_http_result_ms':round((observed-began).total_seconds()*1000),
                        'video_transcribing_s':offset(began),'video_result_s':offset(observed),
                        'hardware':hardware})
telemetry=[]
with (root/'live/tegrastats.txt').open() as source:
    for line in source:
        match=TELEMETRY.search(line)
        if match:
            clock=match[1]
            parsed=(datetime.fromisoformat(clock) if len(clock.split('-')[0])==4
                    else datetime.strptime(clock,'%m-%d-%Y %H:%M:%S')).replace(tzinfo=zone)
            if any(start<=parsed and parsed+timedelta(seconds=1)<=end for start,end in intervals):
                telemetry.append((int(match[2]),int(match[5])))
assert telemetry
summary={'core_voice_requests':evidence,'core_cases_with_expected_verdict_and_ledger':len(evidence),
         'measured_camera_view':'C270 overhead preview of items',
         'response_time_endpoint':'HTTP result including Uno acknowledgment',
         'resource_window':{'samples':len(telemetry),'ram_mean_MB':round(mean(a for a,_ in telemetry),1),
                            'ram_peak_MB':max(a for a,_ in telemetry),
                            'vdd_in_mean_W':round(mean(b for _,b in telemetry)/1000,2),
                            'vdd_in_peak_W':round(max(b for _,b in telemetry)/1000,2)}}
(root/'voice-audit.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,ensure_ascii=False,indent=2))
