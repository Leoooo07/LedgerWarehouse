"""Explain offsetting differences in one exported reconciliation, offline."""
import csv
import sys
from decimal import Decimal
from pathlib import Path


def explain(rows):
    gaps = []
    batch = None
    for row in rows:
        if not row['batch_id'] or batch not in (None, row['batch_id']):
            raise ValueError('Expected one batch')
        batch = row['batch_id']
        booked, credited, gap = (Decimal(row[k]) for k in ('booked','credited','difference'))
        if not all(x.is_finite() and x == x.quantize(Decimal('0.01')) for x in (booked, credited, gap)):
            raise ValueError('Expected finite INR amounts in paise')
        if credited - booked != gap:
            raise ValueError('Inconsistent difference at '+row['reference'])
        if gap or row['status'] != 'Matched':
            gaps.append((row['reference'], gap, row['status']))
    if batch is None:
        raise ValueError('Empty reconciliation')
    gross = sum(abs(x[1]) for x in gaps)
    net = sum(x[1] for x in gaps)
    return net, gross, sorted(gaps, key=lambda x: -abs(x[1]))


def report(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        net, gross, gaps = explain(csv.DictReader(f))
    print(f'# Offset review (INR)\n\nNet {net:,.2f} | Gross differences {gross:,.2f} | Gross less absolute net {gross-abs(net):,.2f}')
    print('\nFinal column assumes only that reference is reconciled to zero. No postings are changed.\n')
    print('| Reference | Status | Gap | Remaining net |\n|---|---|---:|---:|')
    for ref, gap, status in gaps:
        print(f'| {ref} | {status} | {gap:,.2f} | {net-gap:,.2f} |')


if __name__ == '__main__':
    report(sys.argv[1])
