"""Exercise real local Ollama over HTTP through the application. No provider mocks."""
import json
import os
from pathlib import Path
import tempfile
import time
import urllib.request
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import ai
from scripts.benchmark import PROMPTS, percentile

def main():
    model = os.getenv('MODEL_ID','qwen2.5:1.5b')
    url = os.getenv('MODEL_BASE_URL','http://127.0.0.1:11434').rstrip('/')
    if url not in {'http://localhost:11434','http://127.0.0.1:11434'}:
        raise SystemExit("This verification runs only against local Ollama on port 11434.")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),ai.NoRedirect())
    def read(path):
        with opener.open(url+path,timeout=8) as r:
            return json.load(r)
    info=next(m for m in read('/api/tags')['models'] if m['name']==model)
    result={'provider':'Ollama','version':read('/api/version')['version'],'model':model,
            'digest':info['digest'],'details':info['details'],'seed':42,'workflow_runs':[],'routing':[]}
    dest=Path('reports/ollama-v0.2.json')
    def save():
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(json.dumps(result,indent=2)+'\n')
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
          'DATABASE_PATH':str(Path(tmp)/'live.sqlite'),'MODEL_MODE':'local',
          'MODEL_ID':model,'DEMO_PUBLIC_READONLY':'0','DEMO_ANALYST_PASSWORD':'analyst-demo'}):
        from app.main import create_app
        with TestClient(create_app()) as c:
            token=c.post('/v1/auth/login',json={'username':'analyst','password':'analyst-demo'}).raise_for_status().json()['access_token']
            h={'Authorization':'Bearer '+token}
            snap=c.post('/v1/snapshots',headers=h,json={'seed':42}).raise_for_status().json()
            result['source_hash']=snap['hash']
            for expected,prompt in [('sales','Audit the sales pipeline'),('finance','Reconcile invoices and receipts'),('catalog','Review course metadata and taxonomy tags')]:
                start=time.perf_counter()
                data=c.post('/v1/runs',headers={**h,'Idempotency-Key':uuid.uuid4().hex},
                       json={'snapshot_id':snap['id'],'request':prompt,'as_of_date':'2026-12-15'}).raise_for_status().json()
                indices=data.get('evidence_indices',[])
                selected=[data['findings'][i] for i in indices]
                record={'prompt':prompt,'expected':expected,'route':data['workflow'],'plan':data['plan'],
                    'mode':data['mode'],'status':data['status'],'ms':round(1000*(time.perf_counter()-start),2),
                    'explainer_stats':data.get('explainer_stats'), 'evidence_indices':indices,'selected_rules':[f['rule'] for f in selected],
                    'verified_evidence':bool(selected) and data['evidence_verified'] and all(f['message'] in data['summary'] for f in selected),
                    'summary':data['summary'],'findings':len(data['findings']),'proposals':len(data['proposals'])}
                record['passed']=record['plan']['mode']==record['mode']=='local' and record['route']==expected and record['verified_evidence']
                result['workflow_runs'].append(record)
                print(expected,record['passed'],record['plan'],record['selected_rules'],record['ms'],flush=True)
                save()
            for prompt,expected in PROMPTS:
                start=time.perf_counter()
                p=ai.plan(prompt)
                outcome=p['workflow'] if p['intent']=='analyze' else p['intent']
                result['routing'].append({'prompt':prompt,'expected':expected,'outcome':outcome,
                    'correct':outcome==expected,'mode':p['mode'],'model_route':p.get('model_route'), 'stats':p.get('planner_stats'),
                    'ms':round(1000*(time.perf_counter()-start),2)})
                save()
    result['model_measurements'] = {}
    for name, samples in {
        'planner': [p['stats'] for p in result['routing'] if p['stats']],
        'explainer': [r['explainer_stats'] for r in result['workflow_runs'] if r['explainer_stats']],
    }.items():
        timings = [s['elapsed_ms'] for s in samples]
        result['model_measurements'][name] = {
            'requests': len(samples), 'attempts': sum(s['attempts'] for s in samples),
            'timeouts': sum(s['timeout'] for s in samples),
            'invalid_outputs': sum(s['invalid_outputs'] for s in samples),
            'p50_ms': percentile(timings, .50) if timings else None,
            'p95_ms': percentile(timings, .95) if timings else None,
        }
    result['correct']=sum(p['correct'] for p in result['routing'])
    result['fallbacks']=sum(p['mode']=='rules_fallback' for p in result['routing'])
    result['local_routes']=sum(p['mode']=='local' for p in result['routing'])
    result['policy_only']=sum(p['mode']=='rules' for p in result['routing'])
    result['workflow_passes']=sum(r['passed'] for r in result['workflow_runs'])
    save()
    print('Verified live workflows',result['workflow_passes'],'/ 3. Guarded routing',result['correct'],'/',len(PROMPTS),'fallbacks',result['fallbacks'])
    if result['workflow_passes'] != 3:
        raise SystemExit('Live workflow criteria incomplete. See reports/ollama-v0.2.json.')
if __name__=='__main__':
    main()
