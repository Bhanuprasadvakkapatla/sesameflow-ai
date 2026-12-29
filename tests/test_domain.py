"""Independent business logic and fixture verification; standard unittest."""
import copy
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from app.domain import (AS_OF, TAXONOMY, WORKFLOW_TABLES, aging_bucket, evaluate, generate, generate_with_truth,
                        validate, ranked_tags)
from scripts.generate_data import write

class DomainTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data,cls.truth=generate_with_truth()
        cls.clean,cls.issues=validate(cls.data)
        cls.results={w:evaluate(w,cls.clean) for w in WORKFLOW_TABLES}

    def test_seed_reproducible_and_label_separate(self):
        self.assertEqual(generate(42),generate(42));self.assertNotEqual(generate(42),generate(101))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);self.assertEqual(write(p/"a",42),write(p/"b",42))
            self.assertFalse((p/"a"/"truth.json").exists());self.assertTrue((p/"truth"/"a.json").exists())

    def test_structural_derivation_and_immutable_source(self):
        d=generate(); original=copy.deepcopy(d)
        clean,issues=validate(d)
        self.assertEqual(d,original)
        self.assertEqual(Counter(f["rule"] for f in issues),{"F-INVALID":10,"S-06":5,"C-03":10})
        self.assertEqual(len(clean["courses"]),790)

    def test_malformed_and_duplicate_pk(self):
        d=generate();d["accounts"].append(copy.deepcopy(d["accounts"][0]))
        d["opportunities"][1]["account_id"]= []
        d["invoices"][0]["amount_cents"]="1.1"
        d["receipts"][0]["received_date"]="not date"
        clean,issues=validate(d)
        self.assertFalse(any(x["account_id"]=="A-00000" for x in clean["accounts"]))
        self.assertTrue(any(x["rule"]=="F-INVALID" for x in issues))
        self.assertFalse(any(x["opp_id"]=="O-00001" for x in clean["opportunities"]))

    def test_sales_pipeline_arithmetic(self):
        result=self.results["sales"];m=result["metrics"]
        open_rows=[x for x in self.clean["opportunities"] if x["stage"] not in ("closed_lost","closed_won")]
        self.assertEqual(m["open_pipeline_cents"],sum(x["amount_cents"] for x in open_rows))
        self.assertEqual(m["weighted_pipeline_cents"],(sum(x["amount_cents"]*x["probability_bps"] for x in open_rows)+5000)//10000)
        proposals=[f["patch"] for f in result["findings"] if "patch" in f]
        self.assertEqual(len(proposals),12)
        self.assertEqual({p["field"] for p in proposals},{"probability_bps"})
        self.assertTrue(all(p["before"]==2500 and p["after"]==5000 for p in proposals))

    def test_sales_duplicate_pairs_and_order_advisory(self):
        result=self.results["sales"]
        actual={tuple(sorted(e["row_id"] for e in f["evidence"])) for f in result["findings"] if f["rule"]=="S-01"}
        expected={tuple(t["pair"]) for t in self.truth["injections"] if t["rule"]=="S-01"}
        self.assertEqual(actual,expected)
        self.assertTrue(all("patch" not in f for f in result["findings"] if f["rule"]=="S-05"))

    def test_finance_conservation(self):
        result=self.results["finance"];m=result["metrics"]
        self.assertEqual(m["invoice_total_cents"],m["confirmed_allocated_cents"]+m["outstanding_cents"])
        self.assertEqual(m["accepted_receipt_cents"],m["confirmed_allocated_cents"]+m["unapplied_cents"])
        self.assertEqual(sum(m["aging_cents"].values()),m["outstanding_cents"])
        alloc=result["allocations"];self.assertEqual(len(alloc),len({x["receipt_id"] for x in alloc}))
        self.assertEqual(sum(x["amount_cents"] for x in alloc),m["confirmed_allocated_cents"])
        self.assertFalse(any("patch" in f for f in result["findings"]))

    def test_finance_split_exact_and_ambiguity(self):
        result=self.results["finance"];alloc=result["allocations"]
        self.assertEqual(sum(x["amount_cents"] for x in alloc if x["invoice_id"]=="I-00000"),self.clean["invoices"][0]["amount_cents"])
        unalloc={f["evidence"][0]["row_id"] for f in result["findings"] if f["rule"] in ("F-AMBIGUOUS","F-SUGGEST","F-DUPLICATE","F-REF")}
        self.assertFalse(unalloc & {a["receipt_id"] for a in alloc})
        for rule in ("F-AMBIGUOUS","F-SUGGEST","F-PARTIAL","F-OVERPAY","F-REF","F-OVERDUE"):
            self.assertEqual(sum(f["rule"]==rule for f in result["findings"]),10)

    def test_aging_boundaries(self):
        self.assertEqual([aging_bucket(x) for x in (-1,0,1,30,31,60,61,90,91)],["current","current","1-30","1-30","31-60","31-60","61-90","61-90","91+"])

    def test_catalog_pair_guard_and_tag_allowlist(self):
        result=self.results["catalog"]
        actual={tuple(sorted(e["row_id"] for e in f["evidence"])) for f in result["findings"] if f["rule"]=="C-04"}
        expected={tuple(t["pair"]) for t in self.truth["injections"] if t["rule"]=="C-04"}
        self.assertEqual(actual,expected)
        rows={x["course_id"]:x for x in self.clean["courses"]}
        for f in result["findings"]:
            if "patch" in f:
                p=f["patch"];self.assertEqual(p["field"],"tags");self.assertLessEqual(set(p["after"]),set(TAXONOMY[rows[p["row_id"]]["category"]]))
        self.assertEqual(ranked_tags({"title":"Unrelated project","description":"No match","category":"ai"}),[])

    def test_evidence_maps_to_snapshot(self):
        for w,result in self.results.items():
            from app.domain import IDS
            indices={t:{r[IDS[t]]:r for r in self.clean[t]} for t in WORKFLOW_TABLES[w]}
            for f in result["findings"]:
                for e in f["evidence"]:
                    row=indices[e["table"]][e["row_id"]]
                    self.assertTrue(all(row[k]==v for k,v in e["fields"].items()))

if __name__=="__main__":unittest.main()
