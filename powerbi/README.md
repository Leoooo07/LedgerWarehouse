# LedgerWarehouse | Executive review

![Illustrated June figures](june.svg)

This is a static illustration of the fictional dataset. The editable Power BI project has two interactive pages, 18 visuals and 14 DAX measures. Native Power BI Desktop rendering and refresh still need a Windows test.

## Open the sample

1. [Download the repository ZIP](https://github.com/hemantlabs/LedgerWarehouse/archive/refs/heads/main.zip) and extract it. Keep both sibling folders beside Ledger.pbip.
2. Open **powerbi/Ledger.pbip** in Power BI Desktop with project and enhanced report format support enabled. Accept the project prompt only after inspecting the source.
3. Select **Refresh**. The model has no committed cache. With UseSample set to true, it decodes the bundled June CSVs locally.
4. On Receivables, filter West. Open AR should be ₹1,60,000 and overdue should be ₹70,000. Clear the filter to restore ₹2,65,000 open and ₹1,50,000 overdue (56.6%).
5. On Bank controls, select Review repeated reference. TX06 has two bank credits, one ledger payment and zero net difference. Clear the filter to see four exceptions, ₹18,500 in absolute gaps and a signed gap of −₹2,500.

## Refresh from PostgreSQL

Run the [warehouse setup](../README.md#reproduce-the-close). Choose a batch from this query in your own database.

```sql
SELECT id, cutoff, loaded_at FROM finance.batch ORDER BY id DESC;
```

In Transform data → Manage parameters, set PgServer, PgDatabase and SnapshotID to your server, database and numeric batch ID. Set UseSample to false. Apply changes, supply database credentials in Desktop and refresh. The login needs schema usage and read access to finance.receivables and finance.reconciliation. Use a batch with invoices. Never commit credentials, caches or real records.

The model imports a single snapshot. Refresh after changing SnapshotID. AR is at invoice grain and Bank is at reference grain. Their filters stay independent. Joining the two by batch would multiply balances. The July 7 sample has ₹2,74,000 open, ₹1,75,000 overdue, three exceptions and a positive ₹7,500 bank gap.

## Verification

Run `python powerbi/verify.py` in the repository root to check embedded sources, visual bindings and control totals. It does not execute DAX. Inspect [the model](Ledger.SemanticModel/model.bim) for Power Query and DAX expressions. Compare refreshed totals to finance.summary before using a new snapshot.

[Microsoft project format](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report) · [PostgreSQL connector](https://learn.microsoft.com/en-us/power-query/connectors/postgresql)
