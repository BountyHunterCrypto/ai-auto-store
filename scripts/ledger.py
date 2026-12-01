import json, os, requests, hashlib
addr = os.environ["EXODUS_ADDRESS"]
st = "state/orders.json"
orders = json.load(open(st)) if os.path.exists(st) else []
if not orders:
    raise SystemExit(0)
txs = requests.get(f"https://mempool.space/api/address/{addr}/txs", timeout=60).json()
paid = {o["sats"]: o for o in orders if o["status"] == "open"}
for t in txs:
    for v in t.get("vout", []):
        s = v.get("value")
        if s in paid and v.get("scriptpubkey_address") == addr:
            o = paid.pop(s)
            o["status"] = "paid"
            o["txid"] = t["txid"]
            o["license"] = hashlib.sha256(t["txid"].encode()).hexdigest()[:24]
json.dump(orders, open(st, "w"), indent=2)
print(f"{sum(1 for o in orders if o['status']=='paid')} paid")
