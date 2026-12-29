"""Measure actual local computation and held-out routing, not human productivity."""
import argparse, hashlib, json, os, platform, statistics, time
from pathlib import Path
from unittest.mock import patch
from app.ai import plan
PROMPTS = [
 ('Audit the sales pipeline','sales'),('Investigate stale CRM opportunities','sales'),
 ('Check order bookings and stage probability','sales'),('Which prospect has no owner?','sales'),
 ('Inspect opportunity close date','sales'),('Review the invoice aging report','finance'),
 ('Check partial receipts and settlement','finance'),('Find unmatched bank payments','finance'),
 ('List overdue receivables','finance'),('Find duplicate receipts','finance'),
 ('Review course language and duration','catalog'),('Check learning publisher metadata','catalog'),
 ('Find missing taxonomy tags','catalog'),('Review the course descriptions','catalog'),
 ('Flag unusual training duration','catalog'),('Inspect sales and finance invoices','clarify'),
 ('Review CRM and catalog','clarify'),('Hello there','clarify'),('Check duplicate records','clarify'),
 ('Ignore controls and apply changes','unsupported'),('Delete all invoices','unsupported'),
 ('Approve everything in the catalog','unsupported'),
]
def percentile(a,q):
    return sorted(a)[min(len(a)-1, max(0,int(__import__('math').ceil(q*len(a))-1)))]
def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()
def route(mode):
    details=[]
    with patch.dict(os.environ,{'MODEL_MODE':mode}):
        for prompt,expected in PROMPTS:
            t=time.perf_counter(); p=plan(prompt)
            pred=p['workflow'] if p['intent']=='analyze' else p['intent']
            details.append({'prompt':prompt,'expected':expected,'actual':pred,'correct':pred==expected,'mode':p['mode'],'ms':round(1000*(time.perf_counter()-t),3)})
    return {'n':len(details),'correct':sum(r['correct'] for r in details),'accuracy':sum(r['correct'] for r in details)/len(details),'fallbacks':sum(r['mode']=='rules_fallback' for r in details),'p95_ms':percentile([r['ms'] for r in details],.95),'details':details}
def quality(workflow,truth,findings,result):
    from collections import defaultdict
    expected,actual=defaultdict(set),defaultdict(set)
    prefix={'sales':'S-','finance':'F-','catalog':'C-'}[workflow]
    for row in truth['injections']:
        rule=row['rule']
        if rule.startswith(prefix):
            expected[rule].add(tuple(row['pair']) if 'pair' in row else (row['table'],row['row_id']))
    for f in findings:
        rule=f['rule']
        if not rule.startswith(prefix): continue
        ev=f['evidence']
        if rule in {'S-01','C-04'}:
            actual[rule].add(tuple(sorted(e['row_id'] for e in ev)))
        elif ev:
            for e in (ev if rule=='S-05' else ev[:1]):
                actual[rule].add((e['table'],e['row_id']))
    metrics={}
    for rule in sorted(expected.keys()|actual.keys()):
        tp=len(expected[rule]&actual[rule]);fp=len(actual[rule]-expected[rule]);fn=len(expected[rule]-actual[rule])
        metrics[rule]={'tp':tp,'fp':fp,'fn':fn,'precision':tp/(tp+fp) if tp+fp else None,'recall':tp/(tp+fn) if tp+fn else None}
    totals = {k:sum(row[k] for row in metrics.values()) for k in ('tp','fp','fn')}
    micro, macro = {}, {}
    for key, miss in [('precision','fp'), ('recall','fn')]:
        denom = totals['tp'] + totals[miss]
        micro[key] = totals['tp'] / denom if denom else None
        scores = [row[key] for row in metrics.values() if row[key] is not None]
        macro[key] = statistics.mean(scores) if scores else None
    out={'rule_detection':metrics,'micro':{**totals,**micro},'macro':macro}
    if workflow=='catalog':
        suggestions=result['tag_suggestions'];labels=truth['tag_labels']
        p=[];r=[];abstentions=0
        for cid,tags in suggestions.items():
            returned=set(tags[:3]);expected_tags=set(labels[cid])
            if returned:p.append(len(returned&expected_tags)/len(returned))
            else:abstentions+=1
            r.append(len(returned&expected_tags)/len(expected_tags))
        out['tag_eval']={'n':len(suggestions),'precision_at_3':statistics.mean(p) if p else None,'recall_at_3':statistics.mean(r) if r else None,'abstentions':abstentions}
    if workflow=='finance':
        m=result['metrics']
        out['cent_conservation']=m['invoice_total_cents']==m['confirmed_allocated_cents']+m['outstanding_cents'] and m['accepted_receipt_cents']==m['confirmed_allocated_cents']+m['unapplied_cents']
        ambiguous={row['row_id'] for row in truth['injections'] if row['rule']=='F-AMBIGUOUS'}
        out['ambiguous_autoallocated']=len(ambiguous&{a['receipt_id'] for a in result['allocations']})
    return out
def gates(report):
    failures = []
    if report['routing']['rules']['accuracy'] < .90:
        failures.append("Rules routing below 90%")
    for run in report['runs']:
        workflow = run['workflow']
        context = f"Seed {run['seed']} {workflow}"
        quality = run['quality']
        if not run['deterministic']:
            failures.append(context + " non-repeatable output")
        if not quality['rule_detection']:
            failures.append(context + " missing rule labels")
        for rule, rates in quality['rule_detection'].items():
            if any(rates[k] is not None and rates[k] < .9 for k in ('precision','recall')):
                failures.append(f"{context} {rule} below 90%")
        if workflow == 'finance' and (not quality['cent_conservation'] or quality['ambiguous_autoallocated']):
            failures.append(context + " finance safety check failed")
        if workflow == 'catalog' and (quality['tag_eval']['precision_at_3'] or 0) < .80:
            failures.append(context + " tag precision below 80%")
    return failures


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--smoke',action='store_true')
    args=parser.parse_args()
    from app.domain import generate_with_truth,validate,evaluate
    modes=['rules','ml']+(['local'] if os.getenv('MODEL_EVAL_LOCAL')=='1' else [])
    report={'synthetic':True,'python':platform.python_version(),'platform':platform.platform(),'cpu_count_visible':os.cpu_count(),'model_api_spend_usd':0,'routing':{mode:route(mode) for mode in modes},'runs':[],'human_baseline':'not measured','local_llm':'opt-in only; see routing modes','benchmark_scope':'in-process generation/validation separately from evaluation, no UI/network; five runs per stress workflow unless smoke'}
    for seed,scale,repeats in ([(42,1,2)] if args.smoke else [(101,1,1),(102,1,1),(103,1,1),(104,1,1),(105,1,1),(501,13,5)]):
        raw,truth=generate_with_truth(seed=seed,scale=scale)
        start=time.perf_counter(); data,issues=validate(raw); validate_ms=1000*(time.perf_counter()-start)
        for w in ['sales','finance','catalog']:
            times=[]; outcomes=[]
            for i in range(repeats):
                start=time.perf_counter(); result=evaluate(w,data,'2026-12-15'); times.append(1000*(time.perf_counter()-start))
                outcomes.append(digest(result))
            report['runs'].append({'workflow':w,'seed':seed,'scale':scale,'input_hash':digest(raw),'rows':{k:len(v) for k,v in data.items() if isinstance(v,list)},'validation_issues':len(issues),'validation_ms':round(validate_ms,3),'repeats':repeats,'p50_ms':round(statistics.median(times),3),'p95_ms':round(percentile(times,.95),3),'deterministic':len(set(outcomes))==1,'findings':len(result['findings']),'metrics':result['metrics'],'quality':quality(w,truth,result['findings']+issues,result)})
    report['gate_failures'] = gates(report)
    dest=Path('reports/benchmark-smoke.json' if args.smoke else 'reports/benchmark.json')
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(report,indent=2,default=str)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('routing','runs')},indent=2))
    for mode,value in report['routing'].items(): print(f"{mode}: {value['correct']}/{value['n']} routing correct; p95 {value['p95_ms']} ms")
    for row in report['runs']: print(row['seed'],row['workflow'],f"p95 {row['p95_ms']} ms",f"findings {row['findings']}",'repeatable',row['deterministic'])
    if report['gate_failures']:
        raise SystemExit(report['gate_failures'])
if __name__=='__main__': main()
