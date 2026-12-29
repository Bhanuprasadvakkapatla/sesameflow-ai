"""Reproducible synthetic business datasets, strict validation and read-only tools."""
from __future__ import annotations

import copy
import math
import random
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import combinations
from typing import Any

AS_OF = "2026-12-15"
GENERATOR_VERSION = "1.0"
IDS = {"accounts":"account_id","opportunities":"opp_id","orders":"order_id","invoices":"invoice_id",
       "receipts":"receipt_id","courses":"course_id","publishers":"publisher_id"}
STAGES = dict(zip(("prospecting","qualification","proposal","negotiation","closed_won","closed_lost"),
                  (1000,2500,5000,7500,10000,0)))
TAXONOMY = {
    "ai": {"ai-fundamentals":"responsible ai","prompt-design":"prompt design","workplace-skills":"workplace"},
    "leadership":{"team-leadership":"leading teams","coaching":"coaching","feedback":"feedback"},
    "safety":{"workplace-safety":"workplace safety","risk-awareness":"risk awareness","emergency-readiness":"emergency"},
    "analytics":{"spreadsheet-analysis":"spreadsheet","data-literacy":"data literacy","visualization":"visualization"},
    "finance":{"budgeting":"budget","accounting-basics":"accounting","reconciliation":"reconciliation"},
    "communication":{"active-listening":"active listening","business-writing":"business writing","presentation":"presentation"},
    "security":{"cyber-awareness":"cyber awareness","password-safety":"password safety","privacy":"privacy"},
    "productivity":{"time-management":"time management","prioritization":"prioritize","planning":"planning"},
    "customer":{"customer-care":"customer care","service-recovery":"service recovery","empathy":"empathy"},
    "project":{"project-planning":"project planning","agile":"agile","risk-management":"risk management"},
    "quality":{"quality-control":"quality control","process-improvement":"process improvement","root-cause":"root cause"},
    "software":{"programming":"programming","testing":"testing","version-control":"version control"},
    "diversity":{"inclusive-teams":"inclusive teams","accessibility":"accessibility","collaboration":"collaboration"},
    "compliance":{"ethics":"ethics","policy-awareness":"policy awareness","reporting":"reporting"},
    "career":{"career-planning":"career planning","mentoring":"mentoring","continuous-learning":"continuous learning"},
}
LANGUAGES = {"en","es","fr","de","pt"}
LEVELS = {"beginner","intermediate","advanced"}
REGIONS={"north","south","east","west"}
FIELDS={
"accounts":("account_id","name","domain","region","owner","status"),
"opportunities":("opp_id","account_id","stage","amount_cents","probability_bps","close_date","last_activity_date","owner"),
"orders":("order_id","opp_id","account_id","amount_cents","currency","booked_date","status"),
"invoices":("invoice_id","account_id","invoice_date","due_date","amount_cents","currency"),
"receipts":("receipt_id","account_id","invoice_ref","received_date","amount_cents","currency","memo"),
"courses":("course_id","publisher_id","title","description","language","duration_minutes","tags","category","level","status","updated_at"),
"publishers":("publisher_id","name","active"),
}
WORKFLOW_TABLES={"sales":{"accounts","opportunities","orders"},"finance":{"accounts","invoices","receipts"},"catalog":{"courses","publishers"}}
_NUMERIC={"amount_cents","probability_bps","duration_minutes"}
_DATES={"close_date","last_activity_date","booked_date","invoice_date","due_date","received_date","updated_at"}
def norm(value: Any) -> str:
    return " ".join(re.findall(r"[\w]+",str(value).lower()))

def evidence(table, row, fields=None):
    return {"table":table,"row_id":str(row.get(IDS[table],"")),"fields":{k:row.get(k) for k in (fields or row.keys())}}

def finding(rule,message,*items,severity="medium",patch=None):
    out={"rule":rule,"severity":severity,"message":message,"evidence":list(items)}
    if patch is not None: out["patch"]=patch
    return out

def _patch(table,row,field,after):
    return {"table":table,"row_id":row[IDS[table]],"field":field,"before":row[field],"after":after}

def _d(n): return (date.fromisoformat(AS_OF)+timedelta(days=n)).isoformat()

def generate_with_truth(seed=42,scale=1):
    """Generate clean rows, inject documented anomalies, return separately held truth."""
    if not isinstance(scale,int) or scale<1 or scale>100: raise ValueError("scale must be integer 1..100")
    rng=random.Random(seed)
    data: dict[str,list[dict[str,Any]]]={t:[] for t in IDS}
    a,o,b,i,r,c,p=[data[t] for t in IDS]
    for n in range(300*scale):
        a.append(dict(account_id=f"A-{n:05d}",name=f"Fictional Enterprise {seed}-{n:05d}",domain=f"org-{seed}-{n}.example",region=sorted(REGIONS)[n%4],owner=f"Team {n%9}",status="active"))
    for n in range(500*scale):
        # The first 400 opportunities are closed-won and each has a corresponding exact order.
        stage="closed_won" if n<400*scale else rng.choice(["prospecting","qualification","proposal","negotiation","closed_lost"])
        amount=rng.randint(1000,1000000)
        row=dict(opp_id=f"O-{n:05d}",account_id=a[n%len(a)]["account_id"],stage=stage,amount_cents=amount,
                 probability_bps=STAGES[stage],close_date=_d(25),last_activity_date=_d(-5),owner=f"Team {n%9}")
        o.append(row)
        if n<400*scale: b.append(dict(order_id=f"B-{n:05d}",opp_id=row["opp_id"],account_id=row["account_id"],amount_cents=amount,currency="USD",booked_date=_d(0),status="booked"))
    for n in range(500*scale):
        amount=20000+n*103
        i.append(dict(invoice_id=f"I-{n:05d}",account_id=a[n%len(a)]["account_id"],invoice_date=_d(-20),due_date=_d(10),amount_cents=amount,currency="USD"))
    def receipt(inv, amount, suffix=None, **kw):
        row=dict(receipt_id=f"R-{len(r):05d}",account_id=inv["account_id"],invoice_ref=inv["invoice_id"],
                 received_date=_d(-2),amount_cents=amount,currency="USD",memo=f"synthetic receipt {len(r)}")
        row.update(kw); r.append(row); return row
    # 50 split payments create 550 total receipts initially.
    for n,inv in enumerate(i):
        if n>=50*scale: receipt(inv,inv["amount_cents"])
        else:
            part=inv["amount_cents"]//2
            receipt(inv,part); receipt(inv,inv["amount_cents"]-part)
    for n in range(25*scale): p.append(dict(publisher_id=f"P-{n:05d}",name=f"Synthetic Learning Studio {n}",active=True))
    tag_truth={}
    for n in range(800*scale):
        cat=list(TAXONOMY)[n%len(TAXONOMY)]; glossary=TAXONOMY[cat]
        tags=list(glossary)
        phrase=" and ".join(glossary.values())
        row=dict(course_id=f"C-{n:05d}",publisher_id=p[n%len(p)]["publisher_id"],title=f"{cat.title()} practice {seed}-{n:05d}",
                 description=f"Exercise {seed}-{n:05d}: {phrase}.",language="en",duration_minutes=30+n%61,
                 tags=tags.copy(),category=cat,level="beginner",status="active",updated_at=_d(-20))
        c.append(row); tag_truth[row["course_id"]]=tags
    truth={"seed":seed,"generator_version":GENERATOR_VERSION,"as_of":AS_OF,"injections":[],"tag_labels":tag_truth}
    def mark(rule,table,row,**extra): truth["injections"].append({"rule":rule,"table":table,"row_id":row[IDS[table]],**extra})
    for n in range(18):
        a[n]["domain"]=a[100+n]["domain"]; mark("S-01","accounts",a[n],pair=sorted([a[n]["account_id"],a[100+n]["account_id"]]))
    opens=400*scale
    # Keep injected open anomalies off closed-lost stage.
    for n in range(opens,opens+50):
        o[n]["stage"]="proposal"; o[n]["probability_bps"]=5000
    for n in range(25): o[opens+n]["owner"]=""; mark("S-02","opportunities",o[opens+n])
    for n in range(20): o[opens+n]["last_activity_date"]=_d(-31-n); mark("S-03","opportunities",o[opens+n])
    for n in range(12): o[opens+n]["probability_bps"]=2500; mark("S-04","opportunities",o[opens+n])
    for n in range(15):
        b[n]["account_id"]=a[(n+1)%len(a)]["account_id"]; mark("S-05","orders",b[n]); mark("S-05","opportunities",o[n])
    for n in range(5): o[opens+50+n]["account_id"]="A-MISSING"; mark("S-06","opportunities",o[opens+50+n])
    for n in range(8): o[opens+30+n]["close_date"]=_d(-1); mark("S-07","opportunities",o[opens+30+n])
    # Mutate an exact-match region disjoint from the split payments.
    start=50*scale
    split_refs={inv["invoice_id"] for inv in i[:start]}
    by_ref={x["invoice_ref"]:x for x in r if x["invoice_ref"] not in split_refs}
    for n in range(10):
        inv=i[start+n]; rr=by_ref[inv["invoice_id"]]; rr["amount_cents"]-=100; mark("F-PARTIAL","invoices",inv)
        inv=i[start+10+n]; rr=by_ref[inv["invoice_id"]]; rr["amount_cents"]+=100; mark("F-OVERPAY","receipts",rr)
        inv=i[start+20+n]; rr=by_ref[inv["invoice_id"]]; rr["invoice_ref"]=""; mark("F-SUGGEST","receipts",rr)
        inv=i[start+30+n]; rr=by_ref[inv["invoice_id"]]; rr["account_id"]=a[(start+31+n)%len(a)]["account_id"]; mark("F-REF","receipts",rr)
        inv=i[start+40+n]; rr=by_ref[inv["invoice_id"]]; rr["currency"]="EUR"; mark("F-INVALID","receipts",rr)
        inv=i[start+50+n]; rr=by_ref[inv["invoice_id"]]; rr["received_date"]=_d(1); inv["due_date"]=_d(-n-1); mark("F-OVERDUE","invoices",inv)
        inv=i[start+60+n]; rr=by_ref[inv["invoice_id"]]
        # Convert 2 linked receipts to one ambiguity and one quarantined future receipt.
        other=i[start+70+n]; rr2=by_ref[other["invoice_id"]]
        other["account_id"]=inv["account_id"]; other["amount_cents"]=inv["amount_cents"]
        rr["invoice_ref"]=""; rr2["received_date"]=_d(1); mark("F-AMBIGUOUS","receipts",rr)
        inv=i[start+80+n]; rr=by_ref[inv["invoice_id"]]; other=i[start+90+n]; rr2=by_ref[other["invoice_id"]]
        for field in ("account_id","invoice_ref","received_date","amount_cents","currency","memo"): rr2[field]=rr[field]
        mark("F-DUPLICATE","receipts",rr); mark("F-DUPLICATE","receipts",rr2)
    for n in range(25):
        c[n]["description"]=""; mark("C-01","courses",c[n])
    for n in range(15):
        c[40+n]["language"]="xx"; mark("C-02","courses",c[40+n])
    for n in range(20):
        src=c[100+n]; dest=c[150+n]
        for f in ("title","description","publisher_id","category","tags"): dest[f]=copy.deepcopy(src[f])
        tag_truth[dest["course_id"]]=tag_truth[src["course_id"]].copy()
        mark("C-04","courses",dest,pair=sorted([src["course_id"],dest["course_id"]]))
    for n in range(15):
        c[200+n]["tags"]=["unapproved-tag"]; mark("C-05","courses",c[200+n])
    for n in range(10): c[250+n]["duration_minutes"]=0; mark("C-03","courses",c[250+n])
    for n in range(8): c[280+n]["updated_at"]=_d(-366); mark("C-06","courses",c[280+n])
    # Deliberate negative candidates: translations and revisions.
    for n in range(5):
        src=c[310+n]; dest=c[320+n]
        dest.update(title=src["title"],description=src["description"],publisher_id=src["publisher_id"],category=src["category"],tags=src["tags"].copy(),language="es")
        dest2=c[330+n]; dest2.update(title=src["title"]+" revision 2",description=src["description"],publisher_id=src["publisher_id"],category=src["category"],tags=src["tags"].copy())
        tag_truth[dest["course_id"]]=tag_truth[src["course_id"]].copy();tag_truth[dest2["course_id"]]=tag_truth[src["course_id"]].copy()
    return data, truth

def generate(seed=42,scale=1): return generate_with_truth(seed,scale)[0]

def validate(data):
    """Quarantine structural errors; return independent normalized rows and findings."""
    import json
    if not isinstance(data,dict) or set(data)-set(IDS): raise ValueError("Unknown dataset")
    clean: dict[str,list[dict[str,Any]]]={t:[] for t in IDS}; issues=[]
    keys: dict[str,set[str]]={}
    for table in ("accounts","publishers","opportunities","orders","invoices","receipts","courses"):
        rows=data.get(table,[])
        if not isinstance(rows,list): raise ValueError(f"{table} must be list")
        # Duplicate IDs: quarantine every copy, including the first occurrence.
        counts=Counter(str(row.get(IDS[table],"")) for row in rows if isinstance(row,dict))
        for row in rows:
            if not isinstance(row,dict): raise ValueError("Row must be object")
            rr=dict(row); err=[]
            structural=False
            pk=rr.get(IDS[table])
            if not isinstance(pk,str) or not pk.strip() or counts[str(pk)]>1: err.append("missing/duplicate primary key"); structural=True
            if set(rr)-set(FIELDS[table]): err.append("unknown fields"); structural=True
            if set(FIELDS[table])-set(rr): err.append("missing fields"); structural=True
            for field,value in list(rr.items()):
                if field in _NUMERIC:
                    # CSV canonical integers may be converted, decimals and booleans rejected.
                    if isinstance(value,str) and re.fullmatch(r"-?\d+",value): value=int(value); rr[field]=value
                    if type(value) is not int or not -10**14<=value<=10**14: err.append(f"invalid {field}"); structural=True
                elif field in _DATES:
                    try:
                        if not isinstance(value,str) or date.fromisoformat(value).isoformat()!=value: raise ValueError()
                    except (ValueError,TypeError): err.append(f"invalid {field}"); structural=True
                elif field=="tags":
                    if isinstance(value,str):
                        try:
                            parsed=json.loads(value)
                            if isinstance(parsed,list) and all(isinstance(tag,str) for tag in parsed):
                                for tag in parsed:
                                    tag.encode("utf-8")
                                value=parsed
                                rr[field]=parsed
                        except Exception: pass
                    if not isinstance(value,list) or len(value)>100 or any(not isinstance(v,str) or len(v)>256 for v in value):err.append("invalid tags");structural=True
                elif field=="active":
                    if isinstance(value,str) and value.lower() in ("true","false"):value=value.lower()=="true";rr[field]=value
                    if type(value) is not bool:err.append("invalid active");structural=True
                elif not isinstance(value,str) or len(value)>4000:
                    err.append(f"invalid text {field}");structural=True
            fk_bad=False
            for field,ref in (("account_id","accounts"),("opp_id","opportunities"),("publisher_id","publishers")):
                if field in rr and field!=IDS[table] and (not isinstance(rr.get(field),str) or rr.get(field) not in keys.get(ref,set())):err.append(f"invalid {field} reference");fk_bad=True
            if "currency" in rr and rr["currency"]!="USD":err.append("invalid currency");structural=True
            if not structural:
                if "amount_cents" in rr and rr["amount_cents"]<(1 if table in ("invoices","receipts") else 0):err.append("invalid amount")
                if table=="opportunities" and (rr["stage"] not in STAGES or not 0<=rr["probability_bps"]<=10000):err.append("invalid stage/probability")
                if table=="invoices" and rr["due_date"]<rr["invoice_date"]:err.append("due date precedes invoice")
                if table=="accounts" and rr["region"] not in REGIONS:err.append("invalid region")
                if table=="courses" and rr["duration_minutes"]<=0:err.append("invalid duration_minutes")
            if err:
                rule=("S-06" if fk_bad else "S-INVALID") if table in ("accounts","opportunities","orders") else "F-INVALID" if table in ("invoices","receipts") else "C-INVALID"
                if table=="courses" and "duration_minutes" in " ".join(err):rule="C-03"
                issues.append(finding(rule,"Quarantined row: "+", ".join(err),evidence(table,row),severity="high")); continue
            clean[table].append(copy.deepcopy(rr))
        keys[table]={rr[IDS[table]] for rr in clean[table]}
    return clean, issues

def _sales(data,as_of):
    f=[]; a=data["accounts"];o=data["opportunities"];b=data["orders"]; today=date.fromisoformat(as_of)
    pairs=set(); domains=defaultdict(list); tokens=defaultdict(list); comparisons=0; truncated=False
    for row in a:
        if row["domain"].strip(): domains[row["domain"].strip().lower()].append(row)
        for token in set(norm(row["name"]).split()): tokens[row["region"],token].append(row)
    def pair(r1,r2,score):
        key=tuple(sorted([r1["account_id"],r2["account_id"]]))
        if key in pairs:return
        pairs.add(key);f.append(finding("S-01",f"Possible duplicate account; similarity {score:.2f}. Review only.",evidence("accounts",r1,["name","domain","region"]),evidence("accounts",r2,["name","domain","region"])))
    for group in domains.values():
        for r1,r2 in combinations(group,2):
            if len(pairs)>=1000:truncated=True;break
            pair(r1,r2,1.)
        if truncated:break
    # Prefix blocking: Jaccard >= .90 requires shared rare-prefix token, sorted by global frequency.
    prefix=defaultdict(list)
    for row in a:
        words=set(norm(row["name"]).split())
        ordered=sorted(words,key=lambda t:(len(tokens[row["region"],t]),t))
        for token in ordered[:len(ordered)-math.ceil(.9*len(ordered))+1]:
            prefix[row["region"],token].append((row,words))
    seen=set()
    for group in prefix.values():
        if truncated:break
        for (r1,t1),(r2,t2) in combinations(group,2):
            comparisons+=1
            if len(pairs)>=1000 or comparisons>100000:truncated=True;break
            key=tuple(sorted([r1["account_id"],r2["account_id"]]))
            if key in seen or key in pairs:continue
            seen.add(key)
            j=len(t1&t2)/max(1,len(t1|t2))
            if j>=.9:pair(r1,r2,j)
    for row in a:
        if not row["owner"].strip():f.append(finding("S-02","Missing owner. Assign manually.",evidence("accounts",row,["owner"])))
    oidx={row["opp_id"]:row for row in o}; booked: defaultdict[str,int]=defaultdict(int); week=today-timedelta(days=today.weekday())
    bookings=0
    for row in b:
        opp=oidx[row["opp_id"]]
        if row["account_id"]!=opp["account_id"]:
            f.append(finding("S-05","Order account differs from opportunity; excluded from verified booking totals.",evidence("orders",row,["account_id","opp_id","amount_cents"]),evidence("opportunities",opp,["account_id"]),severity="high"))
        elif row["status"]=="booked" and row["booked_date"]<=as_of:
            booked[row["opp_id"]]+=row["amount_cents"]
            if week<=date.fromisoformat(row["booked_date"]):bookings+=row["amount_cents"]
    active=[]
    for row in o:
        ev=lambda *fields:evidence("opportunities",row,fields)
        if not row["owner"].strip():f.append(finding("S-02","Missing opportunity owner.",ev("owner")))
        expected=STAGES[row["stage"]]
        if row["probability_bps"]!=expected:f.append(finding("S-04",f"Stage policy expects {expected} bps; observed {row['probability_bps']} bps.",ev("stage","probability_bps","amount_cents"),patch=_patch("opportunities",row,"probability_bps",expected)))
        if row["stage"]=="closed_won" and booked[row["opp_id"]]!=row["amount_cents"]:f.append(finding("S-05",f"Verified booked total {booked[row['opp_id']]} cents differs from won opportunity.",ev("stage","amount_cents")))
        if row["stage"] in ("closed_won","closed_lost"):continue
        active.append(row)
        if (today-date.fromisoformat(row["last_activity_date"])).days>30:f.append(finding("S-03","Open opportunity inactive for more than 30 days.",ev("last_activity_date","stage")))
        if row["close_date"]<as_of:f.append(finding("S-07","Open opportunity close date has passed.",ev("close_date","stage")))
    weighted=(sum(row["amount_cents"]*row["probability_bps"] for row in active)+5000)//10000
    return {"metrics":{"accounts":len(a),"open_opportunities":len(active),"open_pipeline_cents":sum(x["amount_cents"] for x in active),
        "weighted_pipeline_cents":weighted,"weekly_bookings_cents":bookings,"week_start":week.isoformat(),"duplicate_pairs":len(pairs),"duplicate_scan_truncated":truncated},"findings":f}

def aging_bucket(days):
    if days<=0:return "current"
    if days<=30:return "1-30"
    if days<=60:return "31-60"
    if days<=90:return "61-90"
    return "91+"

def _finance(data,as_of):
    f=[]; invoices={x["invoice_id"]:x for x in data["invoices"] if x["invoice_date"]<=as_of}
    receipts=sorted((x for x in data["receipts"] if x["received_date"]<=as_of),key=lambda x:(x["received_date"],x["receipt_id"]))
    fingerprint=defaultdict(list)
    for row in receipts:
        fingerprint[(row["account_id"],row["received_date"],row["amount_cents"],norm(row["invoice_ref"]),norm(row["memo"]))].append(row)
    duplicates={x["receipt_id"] for group in fingerprint.values() if len(group)>1 for x in group}
    accepted=[]; allocated=0; allocations=[]; remain={k:x["amount_cents"] for k,x in invoices.items()}
    for row in receipts:
        if row["receipt_id"] in duplicates:
            f.append(finding("F-DUPLICATE","Suspected duplicate receipt; excluded from allocation.",evidence("receipts",row),severity="high"))
        else:accepted.append(row)
    blank=[]
    for row in accepted:
        ref=row["invoice_ref"].strip()
        if not ref:blank.append(row);continue
        inv=invoices.get(ref)
        if not inv or inv["account_id"]!=row["account_id"] or inv["invoice_date"]>row["received_date"]:
            f.append(finding("F-REF","Referenced invoice missing, wrong account, or dated after receipt.",evidence("receipts",row),*([evidence("invoices",inv)] if inv else []),severity="high"));continue
        amt=min(remain[ref],row["amount_cents"]);remain[ref]-=amt;allocated+=amt
        if amt:allocations.append({"receipt_id":row["receipt_id"],"invoice_id":ref,"amount_cents":amt})
        if amt<row["amount_cents"]:f.append(finding("F-OVERPAY",f"Receipt surplus {row['amount_cents']-amt} cents remains unapplied.",evidence("receipts",row),evidence("invoices",inv)))
    candidate_idx=defaultdict(list)
    for k,inv in invoices.items():
        if remain[k]>0:candidate_idx[inv["account_id"],remain[k]].append(inv)
    for row in blank:
        candidates=[inv for inv in candidate_idx[row["account_id"],row["amount_cents"]] if 0<=(date.fromisoformat(row["received_date"])-date.fromisoformat(inv["invoice_date"])).days<=30]
        rule, msg=("F-SUGGEST","One candidate; review suggested match") if len(candidates)==1 else ("F-AMBIGUOUS","Several candidates; no automatic allocation") if candidates else ("F-UNMATCHED","No eligible invoice; remains unapplied")
        if len(candidates)>20:msg+=f" ({len(candidates)} total; first 20 evidence rows shown)"
        f.append(finding(rule,msg,evidence("receipts",row),*(evidence("invoices",inv) for inv in candidates[:20])))
    aging: defaultdict[str,int]=defaultdict(int);statuses: Counter[str]=Counter(); invoice_status=[]
    for k,inv in invoices.items():
        balance=remain[k];days=(date.fromisoformat(as_of)-date.fromisoformat(inv["due_date"])).days
        sep="paid" if balance==0 else "unpaid" if balance==inv["amount_cents"] else "partial"
        statuses[sep]+=1; aging[aging_bucket(days)]+=balance
        invoice_status.append({"invoice_id":k,"balance_cents":balance,"status":sep,"overdue":balance>0 and days>0})
        if sep=="partial":f.append(finding("F-PARTIAL",f"Partial payment: {balance} cents outstanding.",evidence("invoices",inv)))
        if balance and days>0:f.append(finding("F-OVERDUE",f"Invoice overdue by {days} days; {balance} cents outstanding.",evidence("invoices",inv)))
    total=sum(x["amount_cents"] for x in invoices.values()); receipt_total=sum(x["amount_cents"] for x in accepted);outstanding=sum(remain.values())
    assert total==allocated+outstanding and receipt_total>=allocated
    return {"metrics":{"invoice_total_cents":total,"accepted_receipt_cents":receipt_total,"confirmed_allocated_cents":allocated,
        "outstanding_cents":outstanding,"unapplied_cents":receipt_total-allocated,"duplicate_receipt_cents":sum(x["amount_cents"] for x in receipts if x["receipt_id"] in duplicates),
        "future_invoice_cents":sum(x["amount_cents"] for x in data["invoices"] if x["invoice_date"]>as_of),
        "future_receipt_cents":sum(x["amount_cents"] for x in data["receipts"] if x["received_date"]>as_of),
        "aging_cents":{k:aging[k] for k in ("current","1-30","31-60","61-90","91+")},"invoice_status_counts":dict(statuses)},
        "findings":f,"allocations":allocations,"invoice_status":invoice_status}

def ranked_tags(course):
    """Only glossary-backed tags in the approved category; abstain on absent match."""
    text=norm(course.get("title","")+" "+course.get("description",""))
    glossary=TAXONOMY.get(course.get("category"),{})
    results=[(tag,len(norm(phrase).split())) for tag,phrase in glossary.items() if f" {norm(phrase)} " in f" {text} "]
    return [tag for tag,_ in sorted(results,key=lambda t:(-t[1],t[0]))[:3]]

def _catalog(data,as_of):
    courses=data["courses"];f=[];complete=0; invalid=set();tag_suggestions={}; candidates: set[tuple[str,...]]=set()
    exact=defaultdict(list); postings=defaultdict(list); vectors: dict[str,dict[str,float]]={};truncated=False
    by_id={row["course_id"]:row for row in courses}
    for row in courses:
        cid=row["course_id"];ev=lambda *fields:evidence("courses",row,fields)
        missing=[key for key in ("title","description","tags") if not row[key] or isinstance(row[key],str) and not row[key].strip()]
        if missing:
            f.append(finding("C-01","Missing metadata: "+", ".join(missing),ev(*missing)))
            invalid.add(cid)
        else: complete+=1
        valid_enum=row["category"] in TAXONOMY and row["language"] in LANGUAGES and row["level"] in LEVELS
        if not valid_enum:
            f.append(finding("C-02","Invalid category, language or level.",ev("category","language","level"),severity="high"));invalid.add(cid)
        if row["duration_minutes"]<=0 or row["duration_minutes"]>480:
            f.append(finding("C-03","Invalid duration" if row["duration_minutes"]<=0 else "Unusually long duration; review",ev("duration_minutes"),severity="high" if row["duration_minutes"]<=0 else "medium"));invalid.add(cid)
        tags=ranked_tags(row);tag_suggestions[cid]=tags
        allowed=TAXONOMY.get(row["category"],{})
        if row["category"] in TAXONOMY and (not set(row["tags"])<=set(allowed) or len(row["tags"])!=len(set(row["tags"])) or not row["tags"]):
            # Preserve uniquely valid existing tags; only add glossary-supported suggestions.
            new=list(dict.fromkeys([x for x in row["tags"] if x in allowed]+tags))
            patch=_patch("courses",row,"tags",new) if new and set(new)<=set(allowed) and new!=row["tags"] else None
            f.append(finding("C-05","Tags outside taxonomy or missing/duplicated; glossary-ranked suggestions are reviewable.",ev("category","tags","title","description"),patch=patch));invalid.add(cid)
        if (date.fromisoformat(as_of)-date.fromisoformat(row["updated_at"])).days>365:
            f.append(finding("C-06","Metadata has not been reviewed for more than 365 days.",ev("updated_at")))
        if row["language"] not in LANGUAGES or not row["title"].strip():continue
        key=(row["language"],row["publisher_id"],norm(row["title"]))
        exact[key].append(cid)
        terms=Counter(norm(row["title"]+" "+row["description"]).split())
        vectors[cid]={term:float(n) for term,n in terms.items()}
        for term in terms:postings[row["language"],term].append(cid)
    for group in exact.values():
        for left,right in combinations(group,2):
            if len(candidates)>=100000:truncated=True;break
            candidates.add(tuple(sorted((left,right))))
        if truncated:break
    # Rare-term blocking limits popular topic terms from creating a quadratic candidate set.
    # Exact title+publisher always compared. Near matches sharing only ubiquitous words may be missed.
    for group in postings.values():
        if truncated:break
        if len(group)<=max(50,len(courses)//20):
            for left,right in combinations(group,2):
                if len(candidates)>=100000:truncated=True;break
                candidates.add(tuple(sorted((left,right))))
    norms={}
    for cid,weights in vectors.items():
        lang=by_id[cid]["language"]
        vectors[cid]=dict((term,count*(math.log((1+len(courses))/(1+len(postings[lang,term])))+1)) for term,count in weights.items())
        norms[cid]=math.sqrt(sum(w*w for w in vectors[cid].values()))
    duplicates=0
    for left,right in sorted(candidates):
        rl,rr=by_id[left],by_id[right]
        # Translation/revision markers require human relationship review, not duplicate proposals.
        if re.search(r"\b(revision|version|edition|translation|translated|v\d+)\b",norm(rl["title"]+" "+rr["title"])):continue
        exact_match=rl["language"]==rr["language"] and rl["publisher_id"]==rr["publisher_id"] and norm(rl["title"])==norm(rr["title"])
        vl,vr=vectors[left],vectors[right]
        score=sum(v*vr.get(k,0) for k,v in vl.items())/(norms[left]*norms[right]) if norms[left]*norms[right] else 0
        if exact_match or score>=.88:
            if duplicates>=1000:truncated=True;break
            duplicates+=1
            f.append(finding("C-04",f"Duplicate candidate; {'exact title/publisher' if exact_match else 'TF-IDF cosine '+format(score,'.3f')}. Never merged automatically.",evidence("courses",rl,["title","publisher_id","language"]),evidence("courses",rr,["title","publisher_id","language"])))
    return {"metrics":{"catalog_rows":len(courses),"complete_rows":complete,"valid_metadata_rows":len(courses)-len(invalid),"duplicate_pairs":duplicates,"duplicate_scan_truncated":truncated,
                "taxonomy_errors":sum(x["rule"]=="C-05" for x in f),"tag_abstentions":sum(not tags for tags in tag_suggestions.values())},
            "findings":f,"tag_suggestions":tag_suggestions}

def evaluate(workflow,data,as_of=AS_OF):
    """Evaluate validated rows; validation findings are supplied by the caller separately."""
    date.fromisoformat(as_of)
    if workflow not in WORKFLOW_TABLES:raise ValueError("Unknown workflow")
    out={"sales":_sales,"finance":_finance,"catalog":_catalog}[workflow](data,as_of)
    out["metrics"]["finding_count"]=len(out["findings"])
    out["metrics"]["findings_by_rule"]=dict(Counter(f["rule"] for f in out["findings"]))
    return out
