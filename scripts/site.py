import json, os, subprocess, hmac, hashlib, shutil
from html import escape
from pathlib import Path
from urllib.parse import urlencode, quote

import qrcode
from qrcode.image.svg import SvgPathFillImage as SVG

OPENSSL = shutil.which('openssl') or next((x for x in (r'C:\Program Files\Git\usr\bin\openssl.exe', r'C:\Program Files\Git\mingw64\bin\openssl.exe') if os.path.exists(x)), None)
if not OPENSSL:
    raise SystemExit('openssl not found; prepend Git\\usr\\bin to PATH')

cfg = json.load(open("state/config.json", encoding="utf-8")) if os.path.exists("state/config.json") else {}
addr = cfg.get("sol_address", "")
per_usd = float(cfg.get("sol_per_usd", 0.0136))
prods = json.load(open("state/products.json", encoding="utf-8")) if os.path.exists("state/products.json") else []
orders = json.load(open("state/orders.json", encoding="utf-8")) if os.path.exists("state/orders.json") else []
salt = os.environ.get("PAGE_KEY_SALT")
if not salt:
    raise SystemExit("Set PAGE_KEY_SALT before generating the site.")

def key_for(slug):
    return hmac.new(salt.encode(), slug.encode(), hashlib.sha256).hexdigest()[:32]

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
        json.dump(cfg, open("state/config.json", "w", encoding="utf-8"), indent=2)
        print(f"sol ${_usd:.2f} -> {per_usd:.6f} SOL/USD")
except Exception as e:
    print(f"price fetch failed, keeping {per_usd:.6f}: {e}")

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
sol_usd = 1 / per_usd
for p in prods:
    o = by_slug[p["slug"]]
    src = f"products/{p['slug']}.md"
    prev = ""
    if os.path.exists(src):
        prev = Path(src).read_text(encoding="utf-8")
        if prev.startswith("# "):
            prev = prev.partition("\n")[2]
        prev = prev[:1200]
        prev = prev.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    sol = f"{o['lamports'] / 1e9:.9f}"
    usd = (o["lamports"] / 1e9) * sol_usd
    query = urlencode({"amount": sol, "label": p["title"], "message": p["slug"]}, quote_via=quote)
    uri = f"solana:{addr}?{query}"
    qr = qrcode.make(uri, image_factory=SVG)
    Path(f"site/products/{p['slug']}.svg").write_text(qr.to_string().decode("utf-8"), encoding="utf-8")
    cards += (f'<article><h2>{escape(p["title"])}</h2>'
              f'<p class="pay">{o["lamports"]} lamports / {sol} SOL / ≈ ${usd:.2f}</p>'
              f'<button class="copy" data-copy="{o["lamports"]}">copy amount</button> '
              f'<button class="copy" data-copy="{addr}">copy address</button>'
              f'<a href="{escape(uri, quote=True)}"><img class="qr" src="products/{p["slug"]}.svg" alt="scan to pay" loading="lazy"></a>'
              '<p>Send the exact lamport amount. The license appears here within 30 minutes.</p>'
              f'<p><code>{addr}</code></p>'
              f'<p><a href="products/{p["slug"]}.md">encrypted file</a></p>'
              f'<details><summary>preview</summary><pre>{prev}</pre></details>'
              f'<p class="how">Decrypt after paying:<br><code>openssl enc -d -aes-256-cbc '
              f'-pbkdf2 -a -A -in FILE.md -pass pass:KEY</code></p>'
              '</article>')

lic = "".join(
    f'<tr><td><code>{o["sig"]}</code></td><td><code>{o["license"]}</code></td>'
    f'<td><code>{key_for(o["slug"])}</code></td></tr>' for o in paid)

open("site/index.html", "w", encoding="utf-8").write(
    '<!doctype html><meta charset=utf-8><title>store</title>'
    '<style>body{font:16px system-ui;max-width:46rem;margin:3rem auto;padding:0 1rem}'
    'article{border-bottom:1px solid #ddd;padding:1.2rem 0}'
    'pre{background:#f6f6f6;padding:.8rem;overflow-x:auto;font-size:12px}'
    '.qr{display:block;width:180px;height:180px}.copy{background:#111;color:#fff;padding:.5rem .9rem;border-radius:4px;'
    'text-decoration:none;display:inline-block}code{font-size:11px}'
    '.pay{font-weight:600;margin:.3rem 0}.how{color:#666;font-size:12px}</style>'
    f'<h1>store</h1><p class="how">Digital goods for developers. Pay with SOL.</p>'
    f'{cards or "<p>nothing yet</p>"}'
    '<h2>licenses</h2><table><tr><th>signature</th><th>license</th><th>key</th></tr>'
    f'{lic or "<tr><td>none</td></tr>"}</table>'
    """<script>
document.addEventListener("click", async event => {
    const button = event.target.closest(".copy");
    if (!button || button.disabled) return;
    const label = button.textContent;
    button.disabled = true;
    try {
        await navigator.clipboard.writeText(button.dataset.copy);
        button.textContent = "copied";
        setTimeout(() => {
            button.textContent = label;
            button.disabled = false;
        }, 1500);
    } catch {
        button.disabled = false;
        window.prompt(label, button.dataset.copy);
    }
});
</script>""")
