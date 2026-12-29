"""Verify the bundled snapshot and every report field without a Power BI installation."""
import base64
import csv
from decimal import Decimal as D
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
model = json.loads((ROOT/"Ledger.SemanticModel/model.bim").read_text(encoding="utf8"))["model"]
tables = {table["name"]: table for table in model["tables"]}
data = {}
for name, filename in (("AR","receivables"),("Bank","reconciliation")):
    table = tables[name]
    source = table["partitions"][0]["source"]["expression"]
    payload = re.search(r'Binary.FromText[(]"([^"]+)"', " ".join(source)).group(1)
    text = base64.b64decode(payload).decode()
    assert text.splitlines() == (ROOT.parent/"example"/(filename+".csv")).read_text().splitlines()
    data[name] = list(csv.DictReader(text.splitlines()))
    assert set(data[name][0]) == {c["sourceColumn"] for c in table["columns"]}
    names = [f["name"].casefold() for f in table["columns"]+table["measures"]]
    assert len(names) == len(set(names))

visuals = list((ROOT/"Ledger.Report/definition/pages").glob("*/visuals/*/visual.json"))
assert len(visuals) == 18
for path in visuals:
    visual = json.loads(path.read_text(encoding="utf8"))["visual"]
    for role in visual["query"]["queryState"].values():
        for item in role["projections"]:
            kind, field = next(iter(item["field"].items()))
            tab = tables[field["Expression"]["SourceRef"]["Entity"]]
            assert field["Property"] in [f["name"] for f in tab[kind.lower()+"s"]], path

ar, bank = data["AR"], data["Bank"]
assert sum(D(r["outstanding"]) for r in ar) == 265000
assert all(D(r["invoiced"])-D(r["received"])==D(r["outstanding"]) for r in ar)
late = [r for r in ar if int(r["days_past_due"])>0 and D(r["outstanding"])>0]
assert len(late)==3 and sum(D(r["outstanding"]) for r in late)==150000
assert sum(D(r["difference"]) for r in bank)==-2500
assert sum(abs(D(r["difference"])) for r in bank)==18500
assert sum(r["status"]!="Matched" for r in bank)==4
print("June controls, source columns and 18 visual bindings passed.")
