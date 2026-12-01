# HANDOFF — ai-auto-store

MODE: you have a shell and it is authenticated. Never say "I can't accept
credentials" — report what is actually missing and ask for that one thing. If
you think a service is unreachable, run a command that proves it before saying
so. Do not summarise this back. Start at the first unchecked STATUS box.
If you have no shell, print each FILE SET block as a labelled code block plus
the runbook, then stop.

GOAL: a storefront that runs itself. AI generates one digital product a day,
commits it, publishes it to GitHub Pages, settles Solana payments. Free public
infrastructure only. Nothing runs on the owner's PC. Niche: developer tooling.
Repo: BountyHunterCrypto/ai-auto-store — PUBLIC, branch master, already pushed.
Owner: BountyHunterCrypto, Windows 11. Exodus wallet holds a receive address
only; the job never touches the wallet.

=== ENVIRONMENT — every past failure was a shell failure, not a code failure ===
- PowerShell ONLY. If the prompt line reads cmd.exe, you are in the wrong
  shell: launch with `powershell`, then Set-Location.
- Path is "$env:LOCALAPPDATA\ai-auto-store" (C:\Users\ryanm\AppData\Local\
  ai-auto-store). $env: is PowerShell; %VAR% is cmd and does not expand here.
- Never start a command with a backslash.
- C:\Windows\System32 is the default cwd. If Get-Location shows it, STOP and
  cd before prompting. Codex with cwd=System32 rg's whole drives and finds
  nothing.
- On any failure: Get-Location, Get-ChildItem, then retry.
- Local: node v26.13.1, python 3.15.2. Actions pins python 3.12 — local version
  is irrelevant, don't chase it.
- Verified clean: gh authed as BountyHunterCrypto with repo+workflow scopes,
  origin set, repo PUBLIC, .github/workflows/{daily,ledger}.yml present, both
  secrets present.

=== MONEY ===
Runtime: 2 calls/cycle, ~1200 output tokens, google/gemini-2.5-flash,
~$0.0005/cycle. cap_cents 500 is a fence, not a forecast. 402 from OpenRouter is
a reservation problem, not insolvency — max_tokens is held against balance.
Fix with /new, smaller max_tokens, or balance. Codex's own brain runs on a
SEPARATE, uncapped key; the store key is hard-limited to $3 and must never be
used for dev work.

=== CREDENTIALS — do not ask ===
OPENROUTER_API_KEY=sk-or-v1-REDACTED
EXODUS_ADDRESS=DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6  (SOLANA, not BTC;
44-char base58; mempool.space rejects it)

=== ARCHITECTURE AND WHY ===
.github/workflows/daily.yml  cron 06:17 UTC: budget -> research -> build ->
site -> commit -> deploy.
.github/workflows/ledger.yml  every 30 min: polls the Solana RPC, marks orders
paid.
products/ generated goods, committed.  site/ static storefront -> Pages.
state/ budget, orders, products, config — committed, because Actions have no
persistent disk.
Crypto only, digital goods only, honour-system paywall, no server, no merchant
account, no KYC, no OAuth. Public repo because private bills Actions minutes.
The daily commit is the 60-day inactivity heartbeat: scheduled runs do not
count as activity, so the commit is load-bearing.
Accepted: cron fires late or drops; no disk; public pipeline; zero sales in week
one is not failure — proof of loop is the success condition.

=== STATUS — work the first unchecked box only ===
[x] Repo created, public, scaffold pushed, Pages enabled, one deployment
[x] gh authed, secrets set, workflows present
[ ] state/config.json holds a valid SOL address (the secret currently may hold
    a stale value — re-set it, do not trust it)
[ ] Overwrite scripts/site.py and scripts/ledger.py per FILE SET: one order per
    product seeded with a unique lamport amount, products copied into
    site/products/, licenses table keyed by tx signature
[ ] gh secret set EXODUS_ADDRESS to the SOL address above
[ ] Rewrite README.md for the SOL flow; tick boxes here
[ ] Commit, push, run daily.yml, confirm green
[ ] Verify everything in VERIFY

=== FILE SET — exact content, no reformatting, no additions ===

state/config.json
{"sol_address": "", "sol_per_usd": 0.01}

scripts/site.py
import json, os, shutil

cfg = json.load(open("state/config.json")) if os.path.exists("state/config.json") else {}
addr = cfg.get("sol_address", "")
per_usd = float(cfg.get("sol_per_usd", 0.01))
prods = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
orders = json.load(open("state/orders.json")) if os.path.exists("state/orders.json") else []

by_slug = {o["slug"]: o for o in orders}
for i, p in enumerate(prods):
    if p["slug"] not in by_slug:
        by_slug[p["slug"]] = {"slug": p["slug"],
                              "lamports": int(round(float(p["price_usd"]) * per_usd * 1e9)) + i,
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
    f'{by_slug[p["slug"]]["lamports"] / 1e9:.3f} SOL</p>'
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

scripts/ledger.py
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
per_usd = float(cfg.get("sol_per_usd", 0.01))

st = "state/orders.json"
orders = json.load(open(st)) if os.path.exists(st) else []
prods = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
by_slug = {o["slug"]: o for o in orders}
for i, p in enumerate(prods):
    if p["slug"] not in by_slug:
        by_slug[p["slug"]] = {"slug": p["slug"],
                              "lamports": int(round(float(p["price_usd"]) * per_usd * 1e9)) + i,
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

=== RUNBOOK ===
1. Write the three files. Set config.json sol_address to the address above.
2. Prove the address:
Invoke-RestMethod -Method Post -Uri https://api.mainnet-beta.solana.com -ContentType application/json -Body '{"jsonrpc":"2.0","id":1,"method":"getBalance","params":["DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6"]}'
Stop and report if it errors.
3. gh secret set EXODUS_ADDRESS --body DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6
4. Rewrite README.md: unique lamport price per product, pay the address, tx
   signature appears in the licenses table, files are honour-system. Keep the
   60-day heartbeat note and the no-checkout limit.
5. git add -A; git commit -m "settle in SOL: lamport order matching, license page, ship products into site"; git push
6. gh workflow run daily.yml; Start-Sleep 15; gh run list --limit 3
   gh run watch $(gh run list --limit 1 --json databaseId --jq '.[0].databaseId')
   On 402 retry once; if it repeats set max_tokens=800 in scripts/llm.py and
   continue. On 429 from the RPC re-run once.

=== VERIFY — print raw output for every line ===
gh secret list
gh run list --limit 3
git log --format="%an %s" -3
Invoke-WebRequest https://bountyhuntercrypto.github.io/ai-auto-store/ -UseBasicParsing | Select-Object StatusCode
git show HEAD:state/budget.json
git show HEAD:state/orders.json
gh workflow list
Pass: both secrets, green runs, commit authored "agent", HTTP 200 containing a
product card, cents above 0 and far under 500, one open order per product with
distinct lamports, daily and ledger active. orders.json must never be empty.
Report pass or fail per line with evidence, then stop.

=== DO NOT ===
- No DB, no framework, no build step.
- No pull_request_target.
- No cap_cents raise without saying so.
- No model change off google/gemini-2.5-flash.
- No bypassing scripts/budget.py.
- No committing .env or the key.
- No claiming a service is unreachable without a command that proves it.

=== OPEN DECISIONS ===
Niche hardcoded to developer tooling. Prices are model guesses, not research.
sol_per_usd 0.01 assumes SOL ~ $100 — edit it when SOL moves. Nothing generates
traffic; distribution stays manual.

# HANDOFF — ai-auto-store

READ THIS FIRST, THEN WORK. Do not summarise it back. Start at the first
unchecked STATUS box and do only that.

MODE: you have an authenticated shell. Never say "I can't accept credentials" —
report what is missing and ask for that one thing. If you think a service is
unreachable, prove it with a command first.

TOOLING: Codex CLI v0.172.0, model GPT-6.2-Astra xhigh, PowerShell 5.1,
Windows 11, owner BountyHunterCrypto. If the shell is cmd.exe you are in the
wrong shell — launch `powershell` first.

GOAL: a storefront that runs itself. AI generates one digital product a day,
commits it, publishes it to GitHub Pages, settles Solana payments. Free public
infrastructure only. Nothing runs on the owner's PC. Niche: developer tooling.
Repo: BountyHunterCrypto/ai-auto-store — PUBLIC, branch master. Exodus holds a
receive address only; the job never touches the wallet.

=== LOG — append one line per completed step, UTC, newest last ===
- 2026-12-01 scaffold pushed, repo public, Pages enabled, secrets set
- 2026-12-01 run 46708986991 fired on pre-SOL code (cancel if still live)

=== ENVIRONMENT — every past failure was a shell failure, not a code failure ===
- PowerShell only. Path "$env:LOCALAPPDATA\ai-auto-store". $env: is PowerShell,
  %VAR% is cmd and does not expand. Never start a command with a backslash.
- If Get-Location shows C:\Windows\System32, STOP and cd before prompting.
- On failure: Get-Location, Get-ChildItem, retry.
- site/products is a symlink (mode 120000) and may be broken. Remove it and use
  a real directory before running site.py:
  Remove-Item site\products -Force -ErrorAction SilentlyContinue
  New-Item -ItemType Directory -Force site\products | Out-Null
- Local node v26.13.1, python 3.15.2. Actions pins 3.12; local is irrelevant.
- Verified clean: gh authed as BountyHunterCrypto (repo+workflow scopes), origin
  set, repo PUBLIC, both workflows present, both secrets present.

=== MONEY ===
Runtime: 2 calls/cycle, 1200 output tokens, google/gemini-2.5-flash, ~$0.0005
per cycle. cap_cents 500 is a fence, not a forecast.
402 is a RESERVATION problem: max_tokens is held against balance before the call
runs. On 402: do not retry more than once. Tick what is done, append to LOG,
commit, then stop and tell the owner to top up and /new.
Work in as few calls as possible. Do not read files you already have below.
Codex's own brain runs on a separate uncapped key; the store key is capped at $3
and must never be used for dev work.

=== CREDENTIALS — do not ask ===
OPENROUTER_API_KEY=sk-or-v1-REDACTED
EXODUS_ADDRESS=DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6
(SOLANA, not BTC. 44-char base58. mempool.space rejects it.)

=== ARCHITECTURE AND WHY ===
daily.yml cron 06:17 UTC: budget -> research -> build -> site -> commit ->
deploy. ledger.yml every 30 min: polls the Solana RPC, marks orders paid.
products/ generated goods, committed. site/ storefront -> Pages. state/ budget,
orders, products, config, committed — Actions have no disk.
Crypto only, digital goods only, honour-system paywall, no server, no merchant
account, no KYC. Public repo because private bills Actions minutes.
The daily commit is the 60-day inactivity heartbeat; scheduled runs do not count
as activity, so the commit is load-bearing.
Zero sales in week one is not failure. Proof of loop is the success condition.

=== STATUS — one box per commit ===
[x] Repo created, public, scaffold pushed, Pages enabled, secrets set
[ ] Cancel stale run: gh run list --limit 5, cancel 46708986991 if not done
[ ] Replace site\products symlink with a real directory (see ENVIRONMENT)
[ ] Write state/config.json with sol_address = the address above
[ ] Prove the address resolves (see RUNBOOK 3), stop if it errors
[ ] Overwrite scripts/site.py (FILE SET)
[ ] Overwrite scripts/ledger.py (FILE SET)
[ ] gh secret set EXODUS_ADDRESS --body DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6
[ ] Rewrite README.md for the SOL flow
[ ] Commit, push, run daily.yml, confirm green
[ ] Verify

=== FILE SET — exact content, no reformatting, no additions ===

state/config.json
{"sol_address": "", "sol_per_usd": 0.01}

scripts/site.py
import json, os, shutil

cfg = json.load(open("state/config.json")) if os.path.exists("state/config.json") else {}
addr = cfg.get("sol_address", "")
per_usd = float(cfg.get("sol_per_usd", 0.01))
prods = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
orders = json.load(open("state/orders.json")) if os.path.exists("state/orders.json") else []

by_slug = {o["slug"]: o for o in orders}
for i, p in enumerate(prods):
    if p["slug"] not in by_slug:
        by_slug[p["slug"]] = {"slug": p["slug"],
                              "lamports": int(round(float(p["price_usd"]) * per_usd * 1e9)) + i,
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
    f'{by_slug[p["slug"]]["lamports"] / 1e9:.3f} SOL</p>'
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

scripts/ledger.py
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
per_usd = float(cfg.get("sol_per_usd", 0.01))

st = "state/orders.json"
orders = json.load(open(st)) if os.path.exists(st) else []
prods = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
by_slug = {o["slug"]: o for o in orders}
for i, p in enumerate(prods):
    if p["slug"] not in by_slug:
        by_slug[p["slug"]] = {"slug": p["slug"],
                              "lamports": int(round(float(p["price_usd"]) * per_usd * 1e9)) + i,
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

=== RUNBOOK ===
1. gh run list --limit 5 ; gh run cancel 46708986991 if still live.
2. Remove the symlink, make a real dir (see ENVIRONMENT).
3. Write config.json with sol_address filled, then prove it:
Invoke-RestMethod -Method Post -Uri https://api.mainnet-beta.solana.com -ContentType application/json -Body '{"jsonrpc":"2.0","id":1,"method":"getBalance","params":["DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6"]}'
4. Write site.py. 5. Write ledger.py.
6. gh secret set EXODUS_ADDRESS --body DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6
7. Rewrite README.md: unique lamport price per product, pay the address, tx
   signature appears in the licenses table, files are honour-system. Keep the
   60-day heartbeat note and the no-checkout limit.
8. git add -A; git commit -m "settle in SOL: lamport matching, license page, ship products into site"; git push
9. gh workflow run daily.yml; Start-Sleep 15; gh run list --limit 3
   gh run watch $(gh run list --limit 1 --json databaseId --jq '.[0].databaseId')
   402 -> max_tokens=800 in scripts/llm.py. 429 -> re-run once.

After EACH numbered step: tick the STATUS box, append a LOG line, commit, push.
Small commits. A 402 must never cost more than the step in flight.

=== VERIFY — raw output per line ===
gh secret list
gh run list --limit 3
git log --format="%an %s" -3
Invoke-WebRequest https://bountyhuntercrypto.github.io/ai-auto-store/ -UseBasicParsing | Select-Object StatusCode
git show HEAD:state/budget.json
git show HEAD:state/orders.json
gh workflow list
Pass: both secrets, green runs, commit authored "agent", HTTP 200 with a product
card, cents above 0 and far under 500, one open order per product with distinct
lamports, daily and ledger active. orders.json never empty.
Report pass or fail per line, then stop.

=== DO NOT ===
- No DB, no framework, no build step.
- No pull_request_target.
- No cap_cents raise without saying so.
- No model change off google/gemini-2.5-flash.
- No bypassing scripts/budget.py.
- No committing .env or the key.

=== OPEN DECISIONS ===
Niche hardcoded to developer tooling. Prices are model guesses, not research.
sol_per_usd 0.01 assumes SOL ~$100 — edit when SOL moves. Nothing generates
traffic; distribution stays manual.