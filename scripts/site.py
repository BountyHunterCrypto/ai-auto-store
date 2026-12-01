import json, os, shutil

cfg = json.load(open("state/config.json")) if os.path.exists("state/config.json") else {}
addr = cfg.get("sol_address", "")
per_usd = float(cfg.get("sol_per_usd", 0.0136))


def _sol_usd():
    import requests
    try:
        r = requests.get("https://api.coingecko.com/api/v3/simple/price",
                         params={"ids": "solana", "vs_currencies": "usd"}, timeout=20)
        r.raise_for_status()
        return float(r.json()["solana"]["usd"])
    except Exception:
        r = requests.get("https://api.binance.com/api/v3/ticker/price",
                         params={"symbol": "SOLUSDT"}, timeout=20)
        r.raise_for_status()
        return float(r.json()["price"])


try:
    _usd = _sol_usd()
    if _usd > 0:
        per_usd = round(1.0 / _usd, 6)
        cfg["sol_per_usd"] = per_usd
        os.makedirs("state", exist_ok=True)
        json.dump(cfg, open("state/config.json", "w"), indent=2)
        print(f"sol ${_usd:.2f} -> {per_usd:.6f} SOL/USD")
except Exception as e:
    print(f"price fetch failed, keeping {per_usd:.6f}: {e}")

prods = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
orders = json.load(open("state/orders.json")) if os.path.exists("state/orders.json") else []

by_slug = {o["slug"]: o for o in orders}
for i, p in enumerate(prods):
    if p["slug"] not in by_slug:
        by_slug[p["slug"]] = {"slug": p["slug"],
                              "lamports": int(round(float(p["price_usd"]) * per_usd * 1e9)) + i + 1,
                              "status": "open", "sig": "", "license": ""}
orders = list(by_slug.values())
os.makedirs("state", exist_ok=True)
json.dump(orders, open("state/orders.json", "w"), indent=2)

os.makedirs("site/products", exist_ok=True)
for p in prods:
    src = f"products/{p['slug']}.md"
    if os.path.exists(src):
        shutil.copy(src, f"site/products/{p['slug']}.md")

paid = [o for o in orders if o["status"] == "paid"]
cards = "".join(
    f'<article><h2>{p["title"]}</h2><p>${p["price_usd"]} / '
    f'{by_slug[p["slug"]]["lamports"]} lamports (~{by_slug[p["slug"]]["lamports"] / 1e9:.3f} SOL)</p>'
    f'<p><a href="products/{p["slug"]}.md">read</a></p>'
    f'<p><code>{addr}</code></p></article>' for p in prods)
lic = "".join(
    f'<tr><td><code>{o["sig"]}</code></td><td><code>{o["license"]}</code></td></tr>'
    for o in paid)
open("site/index.html", "w").write(
    '<!doctype html><meta charset=utf-8><title>store</title>'
    '<style>body{font:16px system-ui;max-width:44rem;margin:4rem auto}'
    'article{border-bottom:1px solid #ddd;padding:1rem 0}code{font-size:12px}</style>'
    f'<h1>store</h1>{cards or "<p>nothing yet</p>"}'
    f'<h2>licenses</h2><table>{lic or "<tr><td>none</td></tr>"}</table>')