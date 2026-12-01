import json, os, time, hashlib, requests

RPC = "https://api.mainnet-beta.solana.com"

def rpc(method, params, tries=3):
    for n in range(tries):
        r = requests.post(RPC, json={"jsonrpc": "2.0", "id": 1,
                                     "method": method, "params": params}, timeout=45)
        if r.status_code == 429:
            time.sleep(4 * (n + 1))
            continue
        r.raise_for_status()
        return r.json().get("result")
    raise SystemExit("rpc rate limited")

cfg = json.load(open("state/config.json")) if os.path.exists("state/config.json") else {}
addr = cfg.get("sol_address", "") or os.environ.get("EXODUS_ADDRESS", "")
if not addr:
    raise SystemExit("no sol address")
per_usd = float(cfg.get("sol_per_usd", 0.0136))

st = "state/orders.json"
orders = json.load(open(st)) if os.path.exists(st) else []
prods = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
by_slug = {o["slug"]: o for o in orders}
for i, p in enumerate(prods):
    if p["slug"] not in by_slug:
        by_slug[p["slug"]] = {"slug": p["slug"],
                              "lamports": int(round(float(p["price_usd"]) * per_usd * 1e9)) + i + 1,
                              "status": "open", "sig": "", "license": ""}
orders = list(by_slug.values())

open_paid = {o["lamports"]: o for o in orders if o["status"] == "open"}
if open_paid:
    sigs = rpc("getSignaturesForAddress", [addr, {"limit": 40}]) or []
    for s in sigs:
        tx = rpc("getTransaction", [s["signature"],
                                    {"encoding": "jsonParsed",
                                     "maxSupportedTransactionVersion": 0}])
        if not tx:
            continue
        for ins in tx["transaction"]["message"].get("instructions", []):
            parsed = ins.get("parsed")
            info = parsed.get("info", {}) if isinstance(parsed, dict) else {}
            if info.get("destination") == addr and info.get("lamports") in open_paid:
                o = open_paid.pop(info["lamports"])
                o["status"] = "paid"
                o["sig"] = s["signature"]
                o["license"] = hashlib.sha256(s["signature"].encode()).hexdigest()[:24]
json.dump(orders, open(st, "w"), indent=2)
print(f"{sum(1 for o in orders if o['status'] == 'paid')} paid")