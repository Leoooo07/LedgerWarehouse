-- Each invoice appears once, regardless of the number of instalments.
CREATE OR REPLACE VIEW receivables AS
WITH settlements AS (
    SELECT batch_id, invoice_id, sum(amount) AS received
    FROM payments GROUP BY batch_id, invoice_id
), balances AS (
    SELECT i.batch_id, b.cutoff, i.invoice_id, c.customer_name, c.region, i.due,
           i.amount AS invoiced, coalesce(s.received,0) AS received,
           i.amount - coalesce(s.received,0) AS outstanding,
           greatest(b.cutoff - i.due, 0) AS days_past_due
    FROM invoices i JOIN customers c USING (batch_id, customer_id)
    JOIN batch b ON b.id=i.batch_id
    LEFT JOIN settlements s USING (batch_id, invoice_id)
)
SELECT *, CASE WHEN outstanding=0 THEN 'Settled'
    WHEN days_past_due=0 THEN 'Current'
    WHEN days_past_due<=30 THEN '01-30'
    WHEN days_past_due<=60 THEN '31-60'
    WHEN days_past_due<=90 THEN '61-90'
    ELSE '91+' END AS age_bucket
FROM balances;

CREATE OR REPLACE VIEW collections AS
SELECT batch_id, cutoff, region, customer_name, invoice_id, outstanding,
       days_past_due, age_bucket,
       row_number() OVER (PARTITION BY batch_id ORDER BY days_past_due DESC,
                          outstanding DESC, invoice_id) AS priority
FROM receivables WHERE outstanding>0 AND days_past_due>0;

-- Summarize each side first. Never multiply amounts across repeated references.
CREATE OR REPLACE VIEW reconciliation AS
WITH ledger AS (
    SELECT batch_id, reference, count(*) AS payments_count, sum(amount) AS booked,
           string_agg(payment_id, ', ' ORDER BY payment_id) AS payment_ids
    FROM payments GROUP BY batch_id, reference
), statement AS (
    SELECT batch_id, reference, count(*) AS credits_count, sum(amount) AS credited,
           string_agg(bank_id, ', ' ORDER BY bank_id) AS bank_ids
    FROM bank GROUP BY batch_id, reference
)
SELECT batch_id, reference, payment_ids, bank_ids, coalesce(booked,0) AS booked,
       coalesce(credited,0) AS credited, coalesce(credited,0)-coalesce(booked,0) AS difference,
       CASE WHEN payments_count>1 OR credits_count>1 THEN 'Review repeated reference'
            WHEN booked IS NULL THEN 'Bank only'
            WHEN credited IS NULL THEN 'Ledger only'
            WHEN booked<>credited THEN 'Amount mismatch'
            ELSE 'Matched' END AS status
FROM ledger FULL JOIN statement USING(batch_id,reference);

CREATE OR REPLACE VIEW summary AS
WITH ar AS (
    SELECT batch_id, sum(invoiced) AS billed, sum(received) AS receipts,
           sum(outstanding) AS open_ar,
           sum(outstanding) FILTER (WHERE days_past_due>0) AS overdue
    FROM receivables GROUP BY batch_id
), checks AS (
    SELECT batch_id, sum(credited) AS bank_credits, sum(difference) AS bank_minus_book,
           count(*) FILTER (WHERE status<>'Matched') AS exceptions
    FROM reconciliation GROUP BY batch_id
)
SELECT b.id AS batch_id, cutoff, coalesce(billed,0) AS billed,
       coalesce(receipts,0) AS receipts, coalesce(open_ar,0) AS open_ar,
       coalesce(overdue,0) AS overdue, coalesce(bank_credits,0) AS bank_credits,
       coalesce(bank_minus_book,0) AS bank_minus_book, coalesce(exceptions,0) AS exceptions
FROM batch b LEFT JOIN ar ON ar.batch_id=b.id LEFT JOIN checks ON checks.batch_id=b.id;
