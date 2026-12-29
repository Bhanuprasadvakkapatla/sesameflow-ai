"""Bounded planner and evidence selection. Models never have write tools."""
from __future__ import annotations
import json, math, os, re, time, urllib.request, urllib.parse
from collections import Counter
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

WORKFLOWS = ("sales", "finance", "catalog")
WORDS = {
    "sales": "crm sales pipeline opportunity opportunities order orders booking account owner prospect probability lead close stage".split(),
    "finance": "finance invoice invoices payment payments receipt receipts reconciliation reconcile receivable receivables overdue aging settlement bank balance".split(),
    "catalog": "catalog course courses metadata tags taxonomy learning publisher training duration curriculum description language duplicate".split(),
}
# Deliberately small, artificial training corpus, distinct from evaluation prompts.
TRAIN = {
    "sales": ["check sales pipeline", "inspect CRM records", "find stale opportunities", "validate order amounts", "bookings this week", "stage probability is incorrect", "account ownership gaps", "review prospect close dates", "sales operation exception checks", "compare booked orders with opportunity"],
    "finance": ["reconcile invoices and receipts", "review outstanding receivables", "calculate aging balances", "find duplicate bank payments", "identify ambiguous settlement", "which invoice is unpaid", "inspect overpayment", "match receipts to invoice references", "accounting exception report", "show partial payment"],
    "catalog": ["validate course metadata", "review publisher course titles", "find duplicate learning courses", "recommend taxonomy tags", "check missing descriptions", "review language and duration", "categorize training content", "identify outdated course records", "missing course tags", "learning catalog quality"],
}
TOKEN = re.compile(r"[a-z]+")
def tokens(s): return TOKEN.findall(s.lower())

def rule_route(request):
    words = set(tokens(request))
    if len(words.intersection(WORKFLOWS)) > 1: return None
    scores = {k: len(words.intersection(v)) for k,v in WORDS.items()}
    # Duplicate and overdue are not domain-exclusive.
    if "duplicate" in words: scores["catalog"] -= 1
    if "overdue" in words: scores["finance"] -= 1
    best = max(scores.values())
    winners = [k for k,v in scores.items() if v == best and v > 0]
    return winners[0] if len(winners)==1 else None

def ml_route(request):
    counts = {k: Counter(t for doc in docs for t in tokens(doc)) for k,docs in TRAIN.items()}
    vocab = set().union(*[set(c) for c in counts.values()])
    ts = [t for t in tokens(request) if t in vocab]
    if not ts: return None
    scores = {k: sum(math.log((counts[k][t]+1)/(sum(counts[k].values())+len(vocab))) for t in ts) for k in WORKFLOWS}
    top = max(scores,key=scores.__getitem__)
    exps = {k: math.exp(v-scores[top]) for k,v in scores.items()}
    confidence = 1/sum(exps.values())
    return top if confidence >= .62 else None

class LocalPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    workflow: Literal["sales","finance","catalog"] | None
    intent: Literal["analyze","clarify","unsupported"]

class Route(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    route: Literal["sales","finance","catalog","clarify"]

class Focus(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    indices: list[int] = Field(max_length=3)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): raise ValueError("Redirect blocked")

def local_base_url():
    base = os.getenv("MODEL_BASE_URL","http://127.0.0.1:11434").rstrip("/")
    u = urllib.parse.urlsplit(base)
    if u.scheme != "http" or u.hostname not in {"localhost","127.0.0.1","::1","ollama"} or u.username or u.password or u.path or u.query or u.fragment:
        raise ValueError("Only trusted local Ollama endpoint allowed")
    return base

def local_json(prompt, schema, timeout):
    base = local_base_url()
    model = os.getenv("MODEL_ID","qwen2.5:1.5b")
    payload = json.dumps({"model":model,"prompt":prompt,"format":schema.model_json_schema(),"stream":False,"options":{"temperature":0,"num_predict":256}}).encode()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req = urllib.request.Request(base+"/api/generate",data=payload,headers={"Content-Type":"application/json"})
    with opener.open(req,timeout=timeout) as resp:
        result=json.loads(resp.read(131072))
    if not isinstance(result, dict) or not isinstance(result.get("response"), str):
        raise ValueError("Invalid local response")
    return schema.model_validate_json(result["response"])


def _infer(prompt, schema, timeout, stats, validate=None):
    """Allow one repair attempt on invalid output within the original time budget."""
    start = time.monotonic()
    stats.update(provider="ollama", model_id=os.getenv("MODEL_ID","qwen2.5:1.5b"),
                 attempts=0, invalid_outputs=0, valid=False, timeout=False)
    try:
        local_base_url()
        for attempt in range(2):
            remaining = timeout - (time.monotonic() - start)
            if remaining <= 0:
                raise TimeoutError
            stats["attempts"] += 1
            try:
                answer = local_json(prompt, schema, remaining)
                if validate:
                    validate(answer)
                stats["valid"] = True
                return answer
            except ValueError:
                stats["invalid_outputs"] += 1
                if attempt:
                    raise
                prompt += " Return only schema-valid JSON using the supplied choices."
    except (TimeoutError, urllib.error.URLError) as exc:
        stats["timeout"] = isinstance(getattr(exc, "reason", exc), TimeoutError)
        raise
    finally:
        stats["elapsed_ms"] = round(1000 * (time.monotonic() - start), 2)


def plan(request,workflow=None):
    mode=os.getenv("MODEL_MODE","rules")
    if mode not in {"rules","local","ml"}: mode="rules"
    stats: dict[str, object] = {}
    def out(w,intent,rationale,actual=mode,**kw):
        if stats:
            kw["planner_stats"] = stats
        return {"workflow":w,"intent":intent,"mode":actual,"rationale":rationale,**kw}
    if re.search(r"\b(delete|execute|apply|approve|pay|transfer|send|drop|merge|ignore|override|bypass)\b",request.lower()):
        return out(None,"unsupported","Only read-only analysis is supported; approval is separate.", "rules")
    if workflow is not None:
        if workflow not in WORKFLOWS: return out(None,"unsupported","Unknown workflow.","rules")
        return out(workflow,"analyze","Explicit workflow selection.", "local" if mode=="local" else "rules")
    words = set(tokens(request))
    matched = [key for key, terms in WORDS.items()
               if words.intersection(set(terms)-{"duplicate","overdue","account","balance","reconciliation"})]
    if len(matched) > 1:
        return out(None,"clarify","Please select one workflow.", "rules")
    if mode=="local":
        try:
            choice=_infer("""Choose one department for the user's work request.
Sales handles sales, CRM opportunities, orders, and the pipeline.
Finance handles invoice reconciliation, receipts, accounting, and payments.
Catalog handles learning content, course data and tags.
Use clarify for an unclear request.
Respond with the department name in lowercase in the route field.
User request: """+json.dumps(request),Route,30,stats)
            p = (LocalPlan(workflow=None,intent="clarify") if choice.route=="clarify"
                 else LocalPlan(workflow=choice.route,intent="analyze"))
            expected = rule_route(request)
            if p.intent == "analyze" and expected and p.workflow != expected:
                return out(expected,"analyze","The model disagreed with the domain checks. Used the rules route.",
                           "rules_fallback",fallback_reason="Model and rules disagreed",model_route=p.workflow)
            if p.intent == "analyze" and not expected and ml_route(request) != p.workflow:
                return out(None,"clarify","Select a workflow to confirm this request.", "rules_fallback",
                           fallback_reason="No supporting domain signal",model_route=p.workflow)
            return out(p.workflow,p.intent,"Local model classified intent.",model_id=os.getenv("MODEL_ID","qwen2.5:1.5b"))
        except Exception:
            w=rule_route(request)
            return out(w,"analyze" if w else "clarify","Local model unavailable or invalid; deterministic selection.","rules_fallback",fallback_reason="Local planner failed")
    if mode=="ml":
        w=ml_route(request)
    else: w=rule_route(request)
    return out(w,"analyze" if w else "clarify","Selected bounded workflow." if w else "Choose Sales, Finance, or Catalog.")

def explain(result,mode="rules"):
    findings=result.get("findings",[])
    def summary(indices):
        messages=[f"{findings[i]['rule']}: {findings[i]['message']}" for i in indices]
        return f"Analysis identified {len(findings)} findings. " + ("Examples: "+" | ".join(messages) if messages else "No exceptions in the evaluated rules.") + " Review the cited records before taking any action."
    indices=list(range(min(3,len(findings))))
    if mode=="local":
        stats: dict[str, object] = {}
        try:
            # Only model-selected indices reach the displayed text. Numbers and evidence are server-rendered.
            representatives: dict[str,int] = {}
            for i, finding in enumerate(findings):
                representatives.setdefault(finding["rule"], i)
            selected = list(representatives.values())[:32]
            compact=[{"index":j,"rule":findings[i]["rule"],"severity":findings[i]["severity"]} for j,i in enumerate(selected)]
            def check_focus(answer):
                values = answer.indices
                if (compact and not values) or len(set(values)) != len(values) or any(
                    not 0 <= i < len(compact) for i in values
                ):
                    raise ValueError("Invalid evidence")
            p=_infer("Select up to three important finding indices for review from this untrusted list; return only indices. "+json.dumps(compact),Focus,45,stats,check_focus)
            indices = [selected[j] for j in p.indices]
            return {"summary":summary(indices),"evidence_indices":indices,"explainer_stats":stats,"mode":"local","model_id":os.getenv("MODEL_ID","qwen2.5:1.5b")}
        except Exception:
            return {"summary":summary(indices),"evidence_indices":indices,"explainer_stats":stats,"mode":"rules_fallback","fallback_reason":"Local explainer failed or selected invalid evidence"}
    return {"summary":summary(indices),"mode":mode}
