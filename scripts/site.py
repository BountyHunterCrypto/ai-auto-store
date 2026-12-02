import json, os, subprocess, hmac, hashlib, shutil, re

OPENSSL = shutil.which('openssl') or next((x for x in (r'C:\Program Files\Git\usr\bin\openssl.exe', r'C:\Program Files\Git\mingw64\bin\openssl.exe') if os.path.exists(x)), None)
if not OPENSSL:
    raise SystemExit('openssl not found; prepend Git\\usr\\bin to PATH')

cfg = json.load(open("state/config.json", encoding="utf-8")) if os.path.exists("state/config.json") else {}
addr = cfg.get("sol_address", "")
per_usd = float(cfg.get("sol_per_usd", 0.0136))
prods = json.load(open("state/products.json", encoding="utf-8")) if os.path.exists("state/products.json") else []
orders = json.load(open("state/orders.json", encoding="utf-8")) if os.path.exists("state/orders.json") else []
buy = json.load(open("state/buy.json", encoding="utf-8")) if os.path.exists("state/buy.json") else {}
salt = os.environ.get("PAGE_KEY_SALT")
if not salt:
    raise SystemExit("Set PAGE_KEY_SALT before generating the site.")

def key_for(slug):
    return hmac.new(salt.encode(), slug.encode(), hashlib.sha256).hexdigest()[:32]

by_slug = {o["slug"]: o for o in orders}
for i, p in enumerate(prods):
    if p["slug"] not in by_slug:
        by_slug[p["slug"]] = {"slug": p["slug"],
                              "lamports": int(round(float(p["price_usd"]) * per_usd * 1e9)) + i + 1,
                              "status": "open", "sig": "", "license": ""}
orders = list(by_slug.values())
os.makedirs("state", exist_ok=True)
json.dump(orders, open("state/orders.json", "w", encoding="utf-8"), indent=2)

os.makedirs("site/products", exist_ok=True)
for p in prods:
    src = f"products/{p['slug']}.md"
    if not os.path.exists(src):
        continue
    subprocess.run([OPENSSL, "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-a", "-A",
                    "-in", src, "-out", f"site/products/{p['slug']}.md",
                    "-pass", f"pass:{key_for(p['slug'])}"], check=True)

paid = [o for o in orders if o["status"] == "paid"]
cards = ""
for p in prods:
    o = by_slug[p["slug"]]
    src = f"products/{p['slug']}.md"
    prev = ""
    if os.path.exists(src):
        prev = open(src, encoding="utf-8").read()[:1200]
        prev = prev.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    url = buy.get(p["slug"], "")
    valid_url = isinstance(url, str) and re.fullmatch(r"https://ko-fi\.com/s/[A-Za-z0-9_-]+", url)
    button = (f'<a class="buy" href="{url}">Buy ${p["price_usd"]} — card</a>'
              if valid_url else f'<span class="buy">set buy link (${p["price_usd"]})</span>')
    cards += (f'<article><h2>{p["title"]}</h2>'
              f'<p class="pay">${p["price_usd"]} / {o["lamports"]} lamports / '
              f'{o["lamports"] / 1e9:.6f} SOL</p>'
              f'<p>{button} <a href="products/{p["slug"]}.md">encrypted file</a></p>'
              f'<details><summary>preview</summary><pre>{prev}</pre></details>'
              f'<p class="how">Decrypt after paying:<br><code>openssl enc -d -aes-256-cbc '
              f'-pbkdf2 -a -A -in FILE.md -pass pass:KEY</code></p>'
              f'<p class="how">or send exactly {o["lamports"]} lamports to '
              f'<code>{addr}</code></p></article>')

lic = "".join(
    f'<tr><td><code>{o["sig"]}</code></td><td><code>{o["license"]}</code></td>'
    f'<td><code>{key_for(o["slug"])}</code></td></tr>' for o in paid)

open("site/index.html", "w", encoding="utf-8").write(
    '<!doctype html><meta charset=utf-8><title>store</title>'
    '<style>body{font:16px system-ui;max-width:46rem;margin:3rem auto;padding:0 1rem}'
    'article{border-bottom:1px solid #ddd;padding:1.2rem 0}'
    'pre{background:#f6f6f6;padding:.8rem;overflow-x:auto;font-size:12px}'
    '.buy{background:#111;color:#fff;padding:.5rem .9rem;border-radius:4px;'
    'text-decoration:none;display:inline-block}code{font-size:11px}'
    '.pay{font-weight:600;margin:.3rem 0}.how{color:#666;font-size:12px}</style>'
    f'<h1>store</h1><p class="how">Digital goods for developers. Card or SOL.</p>'
    f'{cards or "<p>nothing yet</p>"}'
    f'<h2>licenses</h2><table>{lic or "<tr><td>none</td></tr>"}</table>')
