# LedgerWarehouse

**Find who owes you money and which receipts need checking at month-end.** Python loads dated CSV snapshots into PostgreSQL, and SQL views age receivables, rank collections and reconcile the bank.

[![Checks](https://github.com/hemantlabs/LedgerWarehouse/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/hemantlabs/LedgerWarehouse/actions/workflows/check.yml)

**[Power BI executive report](powerbi/README.md)** · [DAX and Power Query](powerbi/Ledger.SemanticModel/model.bim) · [Download project ZIP](https://github.com/hemantlabs/LedgerWarehouse/archive/refs/heads/main.zip)

![June sample control totals](powerbi/june.svg)

**[June close](example/summary.csv) · [Collection queue](example/collections.csv) · [Bank exceptions and matches](example/reconciliation.csv) · [SQL models](sql/marts.sql)**

The sample follows a fictional finance team through June 2026. You can trace the totals back to invoices and bank references.

## How much does the net hide?

[Open the June offset review](example/offsets.md). A ₹2,500 net shortfall contains ₹18,500 of absolute differences. Resolve TX05 alone and the result flips to a ₹7,500 surplus. TX06 still needs review even though its gap is zero. Gross differences measure reconciliation activity, not losses.

Run `python offsets.py example/reconciliation.csv` from the project root with Python 3.10+ to print a Markdown report for one export. No database or packages needed. Run `python -m unittest test_offsets` to verify it.

## June 2026 close

| Control | INR |
| --- | ---: |
| Cumulative invoices through 30 June | 4,50,000.50 |
| Less recorded payments | 1,85,000.50 |
| Open receivables | 2,65,000.00 |
| Of which overdue | 1,50,000.00 |
| Bank credits | 1,82,500.50 |
| Bank minus recorded receipts | −2,500.00 |

**First collection call** · Maple Works owes ₹70,000 on I101, now 102 days overdue after two partial payments. Its separate ₹90,000 invoice is still current. See the [invoice detail](example/receivables.csv).

**Why four exceptions matter** · TX04 is ₹500 short. TX05 is ₹10,000 in the ledger and absent from the June statement. TX08 is an unallocated ₹8,000 credit. TX06 nets to zero, but two credits share one reference. Review the split before clearing it. The ₹2,500 net shortfall alone hides these differences.

## Reproduce the close

Use Python 3.11+ and a dedicated, empty PostgreSQL 17 database. The role must be able to create the finance schema. Use a local login or PostgreSQL password file. Keep credentials and actual records out of Git.

```sh
createdb ledger_demo
python -m pip install -r requirements.txt
export DATABASE_URL=postgresql:///ledger_demo
python warehouse.py --as-of 2026-06-30 --out output/june
python warehouse.py --as-of 2026-07-07 --out output/july
python -m unittest -v
```

On PowerShell, replace the export line with `$env:DATABASE_URL = "postgresql:///ledger_demo"`. Use a fresh output directory per run. To load another complete extract, supply `--input private` with the same four filenames and headers as [data](data).

**Try the cutoff test** · TX05 clears on 1 July. Compare both snapshots after running the commands above.

```sql
SELECT b.id, b.cutoff, r.reference, r.status, r.difference
FROM finance.batch b
JOIN finance.reconciliation r ON r.batch_id = b.id
WHERE r.reference = 'TX05'
ORDER BY b.cutoff, b.id;
```

## Design and controls

- [Loader](warehouse.py) · One transaction for the four sources. Exact input bytes plus cutoff identify an existing snapshot. A changed file creates a new batch. An advisory lock serializes loads. The source hash includes future rows even when excluded from balances.
- [Schema](sql/schema.sql) · Customer dimension, invoice facts, receipt facts and bank credit facts keyed by batch and source ID. Exact decimal INR amounts. Each receipt applies to one invoice.
- [Views](sql/marts.sql) · Aggregate receipts before joining invoices. Group each side by reference before a full outer join. Age open balances from due date, with payments through the cutoff included. A due date equal to cutoff is current.
- [Tests](test_warehouse.py) · Check totals, cutoff, partial payments, repeated references, replay, corrections, failed-load rollback and exports. The suite uses the database configured above and rolls back test changes.
- [Checks](.github/workflows/check.yml) · Each push loads the June sample into PostgreSQL 17 and compares all four exports with the published [example](example) files.
- Filter by one batch ID for totals. The sample is cumulative from inception, not monthly revenue. Repeated references are review signals. No fuzzy matching or automatic journal entries.

This portfolio model uses fictional INR data and positive receipts. It excludes credit notes, refunds, unapplied ledger payments, advances, multicurrency and access administration. It does not schedule refreshes.

[All tools and cases](https://hemantlabs.github.io/hemantlabs/) · [GitHub profile](https://github.com/hemantlabs)

Built by Hemant Raut with OpenAI Codex assistance. MIT license.
