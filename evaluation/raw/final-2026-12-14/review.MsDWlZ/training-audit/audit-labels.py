from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unicodedata
from zipfile import ZipFile

from return_demo.fc.contract import normalize_tools, read_message_calls


def canonical(text):
    return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',text).casefold())


root=Path(sys.argv[1])
out=Path(sys.argv[2])
archive=root/'colab_inputs.zip'
notebook=root/'fine_tuning_colab.ipynb'
code=[cell for cell in json.loads(notebook.read_text())['cells'] if cell['cell_type']=='code']
result={'archive_sha256':sha256(archive.read_bytes()).hexdigest(),
        'notebook_sha256':sha256(notebook.read_bytes()).hexdigest(),
        'colab':{'code_cells':len(code), 'run_count_present':sum(cell.get('execution_count') is not None for cell in code),
                 'has_output':sum(bool(cell.get('outputs')) for cell in code)},
        'splits':{}}
inputs, commands={},{}
mistakes=[]
with TemporaryDirectory(prefix='labmate-labels-') as directory, ZipFile(archive) as package:
    for member in ('labmate_colab.py','labmate_contract.py','labmate_commands.py','classes.csv','weight_db.json'):
        (Path(directory)/member).write_bytes(package.read(member))
    sys.path.insert(0,directory)
    from labmate_colab import check_weight_db, labeled_input

    refs=json.loads(package.read('weight_db.json'))
    for name in ('train.jsonl','validation.jsonl'):
        rows=[json.loads(line) for line in package.read(name).splitlines() if line]
        counts=Counter()
        errors=Counter()
        action_reason=Counter()
        origins=Counter()
        input_commands=[]
        full_inputs=set()
        for index,row in enumerate(rows,1):
            system,user,assistant=row['messages']
            value=user['content']
            payload=json.loads(value) if value.lstrip().startswith('{') else value
            full_inputs.add(json.dumps(payload,ensure_ascii=False,sort_keys=True))
            command=payload['user_command'] if isinstance(payload,dict) else payload
            input_commands.append(canonical(command))
            origins[row['origin']]+=1
            counts['with_intended_utterance']+=int('intended_command' in row)
            counts['commands_with_email_or_mobile_pattern']+=int(bool(re.search(r'\b\w[\w.+-]*@[\w.-]+\.[A-Za-z]{2,}\b|(?<!\d)01[016789][ -]?\d{3,4}[ -]?\d{4}(?!\d)',command)))
            if isinstance(payload,dict):
                counts['transaction_rows']+=1
                counts['with_weekly_rag_items']+=int(bool(payload['RAG_list']))
                counts['with_borrower_fields']+=int('user' in payload or any(set(loan)!={'items'} for loan in payload['loan_db']))
                try:
                    check_weight_db(payload['weight_db'],refs)
                    counts['reference_weights_valid']+=1
                except ValueError as exc:
                    mistakes.append({'split':name,'line':index,'stage':'reference_weights','error':str(exc)})
            else:
                counts['door_rows']+=1
            try:
                regenerated=labeled_input(payload,intended_command=row.get('intended_command'))
                reference=(system['content'],row['tools'],{'tool_calls':assistant['tool_calls']})
                if regenerated==reference:
                    counts['exact_generated_prompt_schema_and_labels']+=1
                if regenerated[2]==reference[2]:
                    counts['exact_generated_labels']+=1
                else:
                    mistakes.append({'split':name,'line':index,'stage':'label_comparison','origin':row['origin']})
            except (ValueError, TypeError, KeyError) as exc:
                mistakes.append({'split':name,'line':index,'stage':'label_generator','error':str(exc)})
            actual=assistant['tool_calls'][0]['function']
            args=actual['arguments']
            action_reason[(args.get('action','close_door'),actual['name'],args.get('reason',''))]+=1
            try:
                normalize_tools(read_message_calls(assistant))
                counts['compatible_with_deployed_normalizer']+=1
            except (ValueError, TypeError, KeyError) as exc:
                errors[str(exc)]+=1
        inputs[name]=full_inputs
        commands[name]=input_commands
        result['splits'][name]={'rows':len(rows),'unique_canonical_commands':len(set(input_commands)),
            'unique_full_inputs':len(full_inputs), **counts,
            'by_action_verdict_and_reason':[
                {'action':action,'verdict':verdict,'reason':reason,'rows':n}
                for (action,verdict,reason),n in sorted(action_reason.items())],
            'origin_counts':origins,'normalizer_error_counts':errors}
train,validate=commands['train.jsonl'],commands['validation.jsonl']
result['overlap']={'full_input':len(inputs['train.jsonl'] & inputs['validation.jsonl']),
                   'command_text_distinct':len(set(train)&set(validate)),
                   'validation_rows_with_seen_command_text':sum(cmd in set(train) for cmd in validate)}
result['label_and_weight_issues']=mistakes
(out/'dataset-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({**{key: {field: value for field,value in values.items() if isinstance(value,int)}
                     for key,values in result['splits'].items()},'overlap':result['overlap'],'issues':len(mistakes)},
                 ensure_ascii=False,indent=2))
