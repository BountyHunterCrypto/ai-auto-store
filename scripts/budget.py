import json, os, datetime, sys
p = "state/budget.json"
os.makedirs("state", exist_ok=True)
month = datetime.datetime.utcnow().strftime("%Y-%m")
d = json.load(open(p)) if os.path.exists(p) else {}
if d.get("month") != month:
    d = {"month": month, "cents": 0, "cap_cents": 500}
json.dump(d, open(p, "w"))
print(f"budget {d['cents']}/{d['cap_cents']} cents")
sys.exit(1 if d["cents"] >= d["cap_cents"] else 0)
