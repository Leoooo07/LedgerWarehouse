import os
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path
from decimal import Decimal
import psycopg
from warehouse import ROOT, load, export

JUNE = date(2026,6,30)


class FinanceTests(unittest.TestCase):
    def setUp(self):
        self.db = psycopg.connect(os.environ["DATABASE_URL"])
        self.addCleanup(self.db.close)  # roll back the outer test transaction
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"data"
        shutil.copytree(ROOT/"data", self.path)
        self.db.execute("SELECT 1")
        self.batch = load(self.db, self.path, JUNE)

    def get(self, query):
        return self.db.execute(query, (self.batch,)).fetchall()

    def test_control_totals(self):
        self.assertEqual(self.get("SELECT billed,receipts,open_ar,overdue,bank_minus_book,exceptions FROM finance.summary WHERE batch_id=%s"),
            [(Decimal("450000.50"),Decimal("185000.50"),265000,150000,-2500,4)])

    def test_partial_and_due_today(self):
        self.assertEqual(self.get("SELECT outstanding,age_bucket FROM finance.receivables WHERE batch_id=%s AND invoice_id IN ('I101','I105') ORDER BY invoice_id"),
                         [(70000,"91+"),(25000,"Current")])
        self.assertEqual(self.get("SELECT invoice_id FROM finance.collections WHERE batch_id=%s ORDER BY priority"),
                         [("I101",),("I106",),("I103",)])

    def test_repeated_reference(self):
        self.assertEqual(self.get("SELECT booked,credited,status FROM finance.reconciliation WHERE batch_id=%s AND reference='TX06'"),
                         [(30000,30000,"Review repeated reference")])

    def test_cutoff_and_replay(self):
        self.assertEqual(load(self.db,self.path,JUNE),self.batch)
        july = load(self.db,self.path,date(2026,7,7))
        self.assertNotEqual(july,self.batch)
        self.assertEqual(self.db.execute("SELECT status FROM finance.reconciliation WHERE batch_id=%s AND reference='TX05'",(july,)).fetchone(),("Matched",))
        self.assertEqual(self.get("SELECT status FROM finance.reconciliation WHERE batch_id=%s AND reference='TX05'"),[("Ledger only",)])

    def test_reject_bad_payments_atomically(self):
        path = self.path/"payments.csv"
        original = path.read_text()
        count = self.db.execute("SELECT count(*) FROM finance.batch").fetchone()
        for item in ["X,I101,2026-06-03,X,90000","P1,I101,2026-06-03,X,5","X,I999,2026-06-01,X,5",
                     "X,I101,2026-06-10,X,5.002","X,I101,2026-02-01,X,1"]:
            with self.subTest(item=item):
                path.write_text(original+item+"\n")
                with self.assertRaises((ValueError,psycopg.IntegrityError)):
                    load(self.db,self.path,JUNE)
                self.assertEqual(self.db.execute("SELECT count(*) FROM finance.batch").fetchone(),count)

    def test_updated_source_creates_new_snapshot(self):
        bank = self.path/"bank.csv"
        bank.write_text(bank.read_text().replace("19500.00","20000.00"))
        new = load(self.db,self.path,JUNE)
        self.assertNotEqual(new,self.batch)
        self.assertEqual(self.db.execute("SELECT exceptions FROM finance.summary WHERE batch_id=%s",(new,)).fetchone(),(3,))
        self.assertEqual(self.get("SELECT exceptions FROM finance.summary WHERE batch_id=%s"),[(4,)])

    def test_reports(self):
        output = self.path/"reports"
        export(self.db,self.batch,output)
        self.assertEqual(len(list(output.glob("*.csv"))),4)
        with self.assertRaises(FileExistsError):
            export(self.db,self.batch,output)
