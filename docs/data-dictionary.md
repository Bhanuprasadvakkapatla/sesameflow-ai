# Synthetic data dictionary

Fixed business date 2026-12-15. Seed 42 local demo; 101–105 evaluation, 501 stress. All money is USD integer cents. Each table uses unique PKs and documented FKs.

| CSV | Raw rows | Key and important columns |
|---|---:|---|
| accounts | 300 | account_id; name, fictitious domain, region, owner, status |
| opportunities | 500 | opp_id; account_id, stage, amount_cents, probability_bps, close_date, last_activity_date, owner |
| orders | 400 | order_id; opp_id, account_id, amount_cents, currency, booked_date, status |
| invoices | 500 | invoice_id; account_id, invoice_date, due_date, amount_cents, currency |
| receipts | 550 | receipt_id; account_id, invoice_ref, received_date, amount_cents, currency, memo |
| courses | 800 | course_id; publisher_id, title, description, language, duration_minutes, tags JSON, category, level, status, updated_at |
| publishers | 25 | publisher_id; name, active |

The generator emits raw CSVs and canonical SHA-256 manifests under data/seed, and separately held injection labels in data/truth. Taxonomy JSON is original glossary-based synthetic policy. Ground truth does not enter model prompts or business tools. Reproduce using `python -m scripts.generate_data`.

Structural issues are quarantined: malformed primary/foreign keys, invalid dates/cents/currency, bad duration. Business exceptions remain in validated data to be examined. Open pipeline excludes closed stages; weekly bookings use Monday through as-of date and exclude mismatched orders; weighted pipeline sums exact basis points then rounds to cents. Finance includes validated, non-future records and excludes duplicates from accepted receipts. Aging partitions outstanding balances; ambiguous and suggested links remain unapplied. Catalog completeness/validity denominators are structurally validated course rows, excluding quarantine; taxonomy suggestions are glossary-ranked and may abstain.
