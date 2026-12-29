"""End-to-end in-process API checks, real local connection attempt, no paid calls."""
import json, tempfile, time, os
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import create_app
from app.ai import plan
from uuid import uuid4
def main():
    result={}
    with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,{'MODEL_MODE':'ml'}):
        c=TestClient(create_app(Path(temp)/'runtime.sqlite'))
        auth=c.post('/v1/auth/login',json={'username':'analyst','password':'analyst-demo'})
        auth.raise_for_status()
        h={'Authorization':'Bearer '+auth.json()['access_token']}
        s=c.post('/v1/snapshots',json={'seed':42},headers=h);s.raise_for_status();sid=s.json()['id']
        runs=[]
        for text in ('Audit the sales pipeline','Review invoice aging','Check learning publisher metadata'):
            start=time.perf_counter()
            r=c.post('/v1/runs',headers={**h,'Idempotency-Key':str(uuid4())},json={'snapshot_id':sid,'request':text,'as_of_date':'2026-12-15','dry_run':True});r.raise_for_status();d=r.json()
            assert d['status']=='completed' and d['mode']=='ml',d
            runs.append({'request':text,'mode':d['mode'],'workflow':d['workflow'],'findings':len(d['findings']),'proposals':len(d['proposals']),'api_ms':round((time.perf_counter()-start)*1000,3)})
        result['actual_ml_api_runs']=runs
    with patch.dict(os.environ,{'MODEL_MODE':'local','MODEL_BASE_URL':'http://127.0.0.1:11434'}):
        p=plan('Reconcile invoices and receipts')
        result['actual_local_adapter_attempt']={k:v for k,v in p.items() if k in ['workflow','mode','intent','fallback_reason','model_id']}
    Path('reports/runtime-verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
