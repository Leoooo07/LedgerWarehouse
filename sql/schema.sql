CREATE SCHEMA IF NOT EXISTS finance;
SET LOCAL search_path = finance, pg_catalog;

CREATE TABLE IF NOT EXISTS batch (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cutoff date NOT NULL,
    fingerprint text NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(cutoff, fingerprint)
);
CREATE TABLE IF NOT EXISTS customers (
    batch_id bigint REFERENCES batch, customer_id text, customer_name text NOT NULL,
    region text NOT NULL, PRIMARY KEY(batch_id, customer_id)
);
CREATE TABLE IF NOT EXISTS invoices (
    batch_id bigint, invoice_id text, customer_id text NOT NULL,
    issued date NOT NULL, due date NOT NULL CHECK(due >= issued),
    amount numeric(16,2) NOT NULL CHECK(amount > 0),
    PRIMARY KEY(batch_id, invoice_id),
    FOREIGN KEY(batch_id, customer_id) REFERENCES customers
);
CREATE TABLE IF NOT EXISTS payments (
    batch_id bigint, payment_id text, invoice_id text NOT NULL,
    paid date NOT NULL, reference text NOT NULL,
    amount numeric(16,2) NOT NULL CHECK(amount > 0),
    PRIMARY KEY(batch_id, payment_id),
    FOREIGN KEY(batch_id, invoice_id) REFERENCES invoices
);
CREATE INDEX IF NOT EXISTS payments_by_invoice ON payments(batch_id, invoice_id);
CREATE TABLE IF NOT EXISTS bank (
    batch_id bigint REFERENCES batch, bank_id text, posted date NOT NULL,
    reference text NOT NULL, amount numeric(16,2) NOT NULL CHECK(amount > 0),
    PRIMARY KEY(batch_id, bank_id)
);
