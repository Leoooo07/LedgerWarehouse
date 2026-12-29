"""Load a dated snapshot and export four PostgreSQL reports."""
import argparse
import csv
import hashlib
import io
import os
import re
from datetime import date
from pathlib import Path
import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parent
SOURCES = {
    "customers": "customer_id,customer_name,region",
    "invoices": "invoice_id,customer_id,issued,due,amount",
    "payments": "payment_id,invoice_id,paid,reference,amount",
    "bank": "bank_id,posted,reference,amount",
}
REPORTS = {"summary": "cutoff", "collections": "priority",
           "receivables": "invoice_id", "reconciliation": "reference"}


def rows(raw, header, cutoff):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    fields = header.split(",")
    if next(reader, None) != fields:
        raise ValueError("Expected header " + header)
    for values in reader:
        values = [v.strip() for v in values]
        if len(values) != len(fields) or not all(values):
            raise ValueError(f"Missing or extra fields on line {reader.line_num}")
        record = dict(zip(fields, values))
        for key in ("issued", "paid", "posted", "due"):
            if key in record:
                record[key] = date.fromisoformat(record[key])
        if any(record[k] > cutoff for k in ("issued","paid","posted") if k in record):
            continue
        if "amount" in record and not re.fullmatch(r"[0-9]{1,14}([.][0-9]{1,2})?", record["amount"]):
            raise ValueError(f"Invalid amount on line {reader.line_num}")
        yield list(record.values())


def load(conn, folder, cutoff):
    data = {t: (folder / (t+".csv")).read_bytes() for t in SOURCES}
    fingerprint = hashlib.sha256(b"v1")
    for payload in data.values():
        fingerprint.update(hashlib.sha256(payload).digest())
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(17092026)")
        for filename in ("schema.sql", "marts.sql"):
            conn.execute((ROOT / "sql" / filename).read_text(encoding="utf-8"))
        args = (cutoff, fingerprint.hexdigest())
        old = conn.execute("SELECT id FROM batch WHERE cutoff=%s AND fingerprint=%s", args).fetchone()
        if old:
            return old[0]
        batch = conn.execute("INSERT INTO batch(cutoff,fingerprint) VALUES (%s,%s) RETURNING id", args).fetchone()[0]
        with conn.cursor() as cur:
            for table, header in SOURCES.items():
                with cur.copy(sql.SQL("COPY {} FROM STDIN").format(sql.Identifier(table))) as stream:
                    for row in rows(data[table], header, cutoff):
                        stream.write_row([batch, *row])
        if conn.execute("""SELECT 1 FROM payments JOIN invoices USING(batch_id, invoice_id)
                           WHERE batch_id=%s AND paid<issued LIMIT 1""", (batch,)).fetchone():
            raise ValueError("Payment before invoice date")
        if conn.execute("SELECT 1 FROM receivables WHERE batch_id=%s AND outstanding<0", (batch,)).fetchone():
            raise ValueError("Payment exceeds invoiced amount")
        return batch


def export(conn, batch, target):
    target.mkdir(parents=True, exist_ok=False)
    for view, order in REPORTS.items():
        query = sql.SQL("SELECT * FROM finance.{} WHERE batch_id=%s ORDER BY {}").format(
            sql.Identifier(view), sql.Identifier(order))
        result = conn.execute(query, (batch,))
        with (target / (view+".csv")).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow([c.name for c in result.description])
            for row in result:
                writer.writerow(["'"+x if isinstance(x,str) and x.startswith(("=", "+", "-", "@")) else x for x in row])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument("--input", type=Path, default=ROOT/"data")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output directory")
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        batch = load(conn, args.input, args.as_of)
        export(conn, batch, args.out)
        print(f"Snapshot {batch} exported to {args.out}")
