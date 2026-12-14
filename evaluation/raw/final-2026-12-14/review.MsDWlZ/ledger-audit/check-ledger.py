from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

from loan_system.loan import LoanStore
from return_demo.fc.ledger import read_ledger, record_success, transaction_history

out=Path(sys.argv[1]).resolve()
database=out/'test.sqlite3'
LoanStore(database).list_loans()
borrower={'group_number':9712,'student_id':'202609712','representative_name':'장부검증1'}
other={'group_number':9713,'student_id':'202609713','representative_name':'장부검증2'}
item='arduino_uno'

def case(user,action,count):
    verb='대여' if action=='borrow' else '반납'
    payload={'user':user,'user_command':f'아두이노 우노 {count}개 {verb}할게요.',
             'weight_sensor':{'status':'stable','grams':round(26.20*count,2)},'RAG_list':[]}
    call={'name':'transaction_success','arguments':{'action':action,'processed_items':[{'item':item,'quantity':count}],
          'missing_items':[],'extra_items':[],'reason':'items_and_weight_match' if action=='borrow' else 'items_weight_and_loan_match'}}
    return payload,call

def persisted():
    with sqlite3.connect(database.as_uri()+'?mode=ro',uri=True) as conn:
        return {key: conn.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                for key,table in (('loans','loans'),('returns','loan_returns'),('receipts','labmate_fc_transactions'))}

def remaining(user):
    return sum(record['quantity'] for entry in read_ledger(database,user) for record in entry['items'])

def reject(operation,payload,call):
    try:
        record_success(database,operation,payload,call)
    except ValueError as exc:
        return str(exc)
    raise AssertionError('The ledger allowed a request that should be rejected.')

borrow_id=uuid4().hex
borrow=case(borrower,'borrow',1)
with ThreadPoolExecutor(max_workers=4) as threads:
    verdicts=list(threads.map(lambda _:record_success(database,borrow_id,*borrow), range(4)))
snapshot=persisted()
assert all(verdict==verdicts[0] for verdict in verdicts) and snapshot=={'loans':1,'returns':0,'receipts':1}
assert remaining(borrower)==1
tests=[{'test':'four_concurrent_calls_same_operation','owners_remaining':1,**snapshot}]
reason=reject(borrow_id,*case(other,'borrow',1))
assert persisted()==snapshot and remaining(other)==0
tests.append({'test':'same_operation_changed_borrower','error':reason,**persisted()})
reason=reject(uuid4().hex,*case(borrower,'return',2))
assert persisted()==snapshot and remaining(borrower)==1
tests.append({'test':'over_return_rolls_back','error':reason,**persisted()})
reason=reject(uuid4().hex,*case(other,'return',1))
assert persisted()==snapshot and remaining(borrower)==1 and not transaction_history(database,other)['loans']
tests.append({'test':'wrong_borrower_keeps_loan','error':reason,**persisted()})
returned_id=uuid4().hex
returned=case(borrower,'return',1)
assert record_success(database,returned_id,*returned)==record_success(database,returned_id,*returned)
assert remaining(borrower)==0 and persisted()=={'loans':1,'returns':1,'receipts':2}
tests.append({'test':'same_return_repeated_once','owners_remaining':0,**persisted()})
(out/'result.json').write_text(json.dumps({'passed':len(tests),'tests':tests},ensure_ascii=False,indent=2)+'\n')
print(f'{len(tests)}/{len(tests)} isolated SQLite checks passed.')
