import csv
import unittest
from pathlib import Path
from offsets import explain


class TestOffsets(unittest.TestCase):
    def setUp(self):
        with Path(__file__).with_name('example').joinpath('reconciliation.csv').open() as f:
            self.rows = list(csv.DictReader(f))

    def test_june(self):
        net, gross, gaps = explain(self.rows)
        self.assertEqual((net, gross, len(gaps)), (-2500, 18500, 4))
        self.assertEqual(net - gaps[0][1], 7500)
        self.assertEqual(gaps[-1][1], 0)

    def test_mixed_batches(self):
        self.rows[-1]['batch_id'] = '2'
        self.assertRaises(ValueError, explain, self.rows)

    def test_tampered_difference(self):
        self.rows[0]['difference'] = '0.01'
        self.assertRaises(ValueError, explain, self.rows)
