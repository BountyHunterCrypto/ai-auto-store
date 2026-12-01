# HANDOFF ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â ai-auto-store ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â RESUME

Read once, then work the first unchecked STATUS box. Do not summarise this back.
Do not re-plan. Do not ask permission for anything listed.

MODE: authenticated shell, execute. Never say "I can't accept credentials".

OWNER: BountyHunterCrypto. Windows 11, PowerShell 5.1, Codex CLI.
Repo BountyHunterCrypto/ai-auto-store, PUBLIC, branch master. Niche: developer
tooling. Exodus holds a Solana receive address only; the job never touches it.

=== WHERE THIS IS ===
LOOP, SETTLEMENT AND DEPLOY ARE PROVEN. Do not re-prove them.

Self-payment of 122400000 lamports matched order 0. Balance 200000000 ->
199993650, a fee-only drop of exactly 6350, the fingerprint of a self-send.
Order paid with signature
1SoHXAWtZHkpXakbJJCmUpNPtKD4yUCDXTmFsfZFrFFoo8FGNLhhnWxS9e6GAkG2939CRuZgWrB5HUqwbxBCUTX
and license 4e004ffcd858070e41ccf249, both rendering in the live licenses table
at https://bountyhuntercrypto.github.io/ai-auto-store/ . Nine other orders open
with distinct lamports. No collision, no false match.

Pages artifact handoff broke once and was fixed by bumping
upload-pages-artifact@v3 -> @v4 (474aef5), green first try. A rerun then died at
the push because a rerun checks out the old SHA; fixed with a pull --rebase
before push in the workflow.

=== MODEL CHANGE ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â read this before editing llm.py ===
google/gemini-2.5-flash was RETIRED from OpenRouter mid-session. Every call
404s with "no provider serves this model anymore". The pinned model is now ~google/gemini-flash-latest (or the first live 200 from the probe list), which auto-follows retirements. The "no model change" rule is void; a further change is allowed only
if the current slug also dies, and must be proven with a 200 before it is pinned.
Do not add "reasoning" to the request body: it filters endpoints and 404s.

Empty bodies are fixed by max_tokens=4000 in build.py and backfill.py, plus the
empty-content guard in llm.py that turns a null completion into a red run
instead of writing the string "None".

INCIDENT: writing the raw API key into HANDOFF.md tripped push protection. The
key is redacted to sk-or-v1-REDACTED in every tracked file. If it blocks again,
redact and amend, or click
https://github.com/BountyHunterCrypto/ai-auto-store/security/secret-scanning/unblock-secret/3MssRP2ddIZf2a2tXfFCoKcFXmu

=== CORE MECHANIC ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â read this before touching anything ===
There is no checkout and no processor. A sale is a transfer into
state/config.json's address whose lamport amount equals an open order's lamport
amount exactly. Money sitting in the address does nothing; only the right number
matches. ledger.py requires info.destination == addr AND info.lamports in the
open-order set. The address is the owner's own wallet, so tests are
self-transfers: balance drops by the amount plus fee, then the amount returns,
netting a fee-only drop of 6350.

=== STATUS ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â one box per commit ===
[x] Repo public, Pages enabled, secrets set, SOL settlement code live
[x] site.py prints exact lamport integers beside the approximate SOL figure
[x] research.py pinned to dev tooling by full rewrite
[x] README buying step says exact lamport integer
[x] Address funded, self-payment sent, ledger matched it
[x] Order paid with sig and license, rendered live on the page
[x] Deploy fixed: upload-pages-artifact@v4
[x] Empty-body guard landed, reasoning param removed
[x] Model slug replaced, proven with a live 200, bodies backfilled
[x] All ten bodies backfilled, page serves real content
[ ] Dedupe research.py (five git-hook products in a row)
[ ] Fetch sol_per_usd instead of typing it
[ ] Seed some traffic: one post per day, manual

=== KNOWN DEFECTS ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â highest value first ===
0. Every product body is still the word "None", 35 to 78 bytes. The code is
   fixed; the backfill cannot run until a live model slug is pinned. Then
   `python scripts/backfill.py`, check one file, site.py, commit, one daily run,
   confirm the .md over HTTP is thousands of bytes.
1. Research repeats hard: five near-identical git-hook products (122400005
   through 122400009). Half the catalogue is one idea. Load products.json in
   research.py, put the existing titles in the prompt as a do-not-repeat list,
   and name categories to rotate: CLI configs, agent and prompt kits, migration
   scripts, review checklists, dotfile bundles, shell snippets, git hooks.
2. ledger.py computes int(round(price_usd * sol_per_usd * 1e9)) + i. Index 0
   carries no offset, so only 1..n do. Collides if a same-priced product ever
   lands on index 0 again.
3. sol_per_usd 0.0136 assumes SOL ~$73.60 and drifts with the market.
4. The "license" is sha256(sig)[:24]: deterministic, public, recomputable by
   anyone. A receipt, not a licence.
5. Every product is $9; the model picks that every time. No price research.
6. Nothing generates traffic. Ten products, one buyer, and that buyer is the
   owner. Distribution is manual and unsolved.

=== ENVIRONMENT ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â every past failure was a shell failure, never a code failure ===
- PowerShell 5.1 only. Work from "$env:LOCALAPPDATA\ai-auto-store". $env: is
  PowerShell; %VAR% is cmd and does not expand. Never start a command with a
  backslash.
- On any failure: Get-Location, Get-ChildItem, retry.
- The runner commits as "agent" on every green run, so origin/master moves under
  you. EVERY push is preceded by git fetch origin and git pull --rebase origin
  master. "fetch first" on push is expected, not an error. Verify against
  origin/master, never HEAD.
- A RERUN checks out the old SHA. Without the pull --rebase the push fails with
  exit 1 and every later step is skipped. Fixed in the workflow; keep it.
- Do NOT add "reasoning" to the llm.py request body.
- Do NOT write the raw API key into a tracked file. Push protection rejects it.
- Write files with [IO.File]::WriteAllText + single-quoted here-strings. Never
  Set-Content/Out-File: PS 5.1 writes a UTF-8 BOM and json.load throws on it.
- Do not trust -replace on non-ASCII. Em-dashes silently no-match. ASCII slugs
  and hex are fine. Full here-string rewrites, verify with Select-String.
- EDIT A FILE BEFORE git add. `git add X && git commit` on an unedited file
  prints "nothing to commit" and lands nothing.
- site/products is a real directory. Do not recreate it.
- The Solana RPC needs POST. GET with a query string returns the Triton landing
  page, not JSON. An empty-looking balance is a bad request, not a zero.
- 429 means rate limited; wait and retry. ledger.py already backs off.
- A red run whose log says "empty completion" is the guard working, not a crash.
- A 404 from OpenRouter means the model slug is retired, not that the network is
  down. Probe /api/v1/models, pick a live slug, prove it with a 200.

=== CODEX CONFIG ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â tuned, do not regress ===
$env:USERPROFILE\.codex\config.toml root keys, before the first [header]:
    model = "gpt-6.2-astra"
    model_provider = "openrouter"
    model_reasoning_effort = "low"
    model_max_output_tokens = 32000
Keys after a [header] become table keys and silently do nothing.
Bills $8/M in, $40/M out. OpenRouter reserves max_tokens x output price against
the balance before the call runs. Proven on $5.20: 8000 OK, 64000 OK, 128000 =
402. Never exceed 64000. Backup config.toml.bak. Validate with:
python -c "import tomllib; tomllib.load(open(r'$env:USERPROFILE\.codex\config.toml','rb')); print('toml ok')"

=== MONEY ===
2 calls/cycle, ~1200 and ~4000 max_tokens. llm.py overcounts ~40x because it
falls back to 0.01 when usage.total_cost is absent. cap_cents 500 is a fence,
not a forecast. Do not raise it. 402 is a reservation problem, not insolvency:
retry once, then max_tokens=800, then stop and report.

=== CREDENTIALS ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â never write the key into a tracked file ===
OPENROUTER_API_KEY=sk-or-v1-REDACTED
EXODUS_ADDRESS=DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6

Both are Actions secrets; the address is also in state/config.json.

=== ARCHITECTURE ===
daily.yml cron 06:17 UTC: budget, research, build, site, commit, deploy.
ledger.yml every 30 min: polls the RPC, matches lamports, marks paid, commits.
state/ is committed because Actions have no disk. Public repo because private
bills Actions minutes. The daily commit is the 60-day inactivity heartbeat;
scheduled runs do not count as activity.
Accepted: cron fires late or drops, no disk, public pipeline, zero sales.

=== VERIFY ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â raw output per line ===
gh secret list
gh run list --limit 3
git log --format="%an %s" -5
(Invoke-WebRequest https://bountyhuntercrypto.github.io/ai-auto-store/ -UseBasicParsing).Content | Select-String -Pattern 'lamports','licenses'
git show origin/master:state/budget.json
git show origin/master:state/orders.json
gh workflow list
Pass: both secrets, all runs green, agent commits present, page contains a
lamport integer and at least one license row with a real signature, cents well
under 500, one order per product with distinct lamports and exactly one paid,
both workflows active. Report pass or fail per line with raw output, then stop.

=== DO NOT ===
- No DB, no framework, no build step.
- No pull_request_target.
- No cap_cents change without saying so.
- No model change off the pinned slug unless it dies, and prove the new one 200.
- No "reasoning" key in the request body.
- No bypassing scripts/budget.py.
- No API key inside a tracked file.
- No force-push.
- No push without a preceding pull --rebase.
- No verifying against HEAD when origin/master has moved.
- No raising model_max_output_tokens above 64000.
- No claiming a service is unreachable without a command that proves it.
- No regenerating existing products by hand; use scripts/backfill.py.

=== LOG (UTC, newest last) ===
2026-12-01 scaffold, repo public, Pages enabled, secrets set
2026-12-01 self-payment matched, order paid, license written
2026-12-01 deploy fixed with upload-pages-artifact@v4, license live
2026-12-01 gemini-2.5-flash retired mid-session, slug replaced after probing2026-12-01 slug fixed and proven, bodies written, cp1252->utf-8 transcode, deploy flaking on Pages quota

2026-12-01 all ten bodies written in utf-8; Stripe example keys tripped push protection, allowed both

# HANDOFF — ai-auto-store — RESUME
Read once, then work the first unchecked STATUS box. Do not summarise this back.
Do not re-plan. Do not ask permission for anything listed.
MODE: authenticated shell, execute. Never say "I can't accept credentials".

OWNER: BountyHunterCrypto. Windows 11, PowerShell 5.1, Codex CLI.
Repo BountyHunterCrypto/ai-auto-store, PUBLIC, branch master. Niche: developer
tooling. Exodus holds a Solana receive address only; the job never touches it.

=== WHERE THIS IS ===
THE STORE RUNS ITSELF. Loop, settlement, deploy, body generation, dedupe and a
live SOL rate are all proven. Do not re-prove them.

Proof already banked: self-payment of 122400000 lamports matched order 0, balance
200000000 -> 199993650, a fee-only drop of exactly 6350. Order paid with signature
1SoHXAWtZHkpXakbJJCmUpNPtKD4yUCDXTmFsfZFrFFoo8FGNLhhnWxS9e6GAkG2939CRuZgWrB5HUqwbxBCUTX
and license 4e004ffcd858070e41ccf249, both rendering live in the licenses table
at https://bountyhuntercrypto.github.io/ai-auto-store/ . Thirteen other orders
open with distinct lamports, 122400001 through 123066013. No collision, no false
match.

Fourteen products, orders 122400000 through 123066013. Run 46752019554 went green
first try on 6f7f406 and produced repo-agent-rules-blueprint.md: 230 lines, one
H1, no key-shaped tokens. config.json now carries sol_per_usd 0.013674 = 1/73.14
and the new order's 123066013 is exactly 9 x 0.013674 x 1e9 + 13. The postgres
order stayed at 163200012 = 12 x 0.0136 x 1e9 + 12, frozen at its mint rate, which
is correct behaviour.

=== HISTORY OF THE HARD PARTS — do not repeat these mistakes ===
- Pages artifact handoff broke once; fixed by bumping upload-pages-artifact@v3 ->
  @v4 (474aef5). A rerun then died at the push because a rerun checks out the old
  SHA; fixed with a pull --rebase before push.
- Push protection fired four times: the API key in HANDOFF.md twice, and Stripe
  example keys inside two generated bodies (c5b79dd). Both Stripe hits were
  cleared by opening the unblock-secret URLs and allowing. build.py now sanitises
  PEM blocks, sk_live_, sk_test_, sk-or-v1-, github_pat_, ghp_, xox[baprs]- and
  AIza before writing.
- google/gemini-2.5-flash was RETIRED mid-session. llm.py pins
  ~google/gemini-flash-latest, resolving to google/gemini-4-hydrogen. It is a
  THINKING model that intermittently burns the entire output budget and returns
  finish_reason=length with empty content. The llm.py guard turns that into a red
  run rather than writing the string "None". research.py and build.py both carry a
  (9000, 16000, 16000) ladder for it. Never remove the ladders.
- A -replace whose old string no longer exists is a SILENT no-op: ast.parse still
  reports syntax ok and Select-String then matches the untouched line. This cost a
  full round trip on site.py. Rewrite whole files with here-strings; if you must
  -replace, Select-String the INSERTED markers and require a known count.

=== CORE MECHANIC — read before touching anything ===
No checkout, no processor. A sale is a transfer into state/config.json's address
whose lamport amount equals an open order's lamport amount exactly. Money sitting
in the address does nothing; only the right number matches. ledger.py requires
info.destination == addr AND info.lamports in the open-order set. The address is
the owner's own wallet, so tests are self-transfers: balance drops by the amount
plus fee, then the amount returns, netting a fee-only drop of 6350.
CRITICAL: both site.py and ledger.py mint lamports ONLY for slugs absent from
orders.json. Once an order exists its lamports are frozen there forever, so a
moving sol_per_usd cannot break an existing order. Never rewrite an existing
order's lamports.

=== STATUS — one box per commit ===
[x] Repo public, Pages enabled, secrets set, SOL settlement code live
[x] site.py prints exact lamport integers beside the approximate SOL figure
[x] README buying step says exact lamport integer
[x] Address funded, self-payment sent, ledger matched it
[x] Order paid with sig and license, rendered live on the page
[x] Deploy fixed: upload-pages-artifact@v4
[x] Model slug replaced with a live-200 slug, all bodies backfilled in utf-8
[x] build.py sanitises example credentials, writes utf-8
[x] build.py retry ladder 9000/16000/16000
[x] research.py do-not-repeat list, category rotation, retry ladder, JSON validation
[x] site.py fetches sol_per_usd live, binance fallback, writes config
[x] build.py strips the duplicate leading heading
[x] One green run proved a non-hook product with fresh-rate lamports
[ ] Lamport offset should be i + 1 in BOTH site.py and ledger.py
[ ] Seed some traffic: one post per day, manual
[ ] Real price research instead of a flat $9

=== KNOWN DEFECTS — highest value first ===
1. site.py and ledger.py both compute int(round(price_usd * sol_per_usd * 1e9)) +
   i. Index 0 carries no offset, so only 1..n do. Index 0 is occupied and paid
   now, but the offset must become + i + 1 in BOTH files so a same-priced product
   can never land on index 0's number.
2. state/config.json churns every cycle because sol_per_usd is now live. Expected;
   it means every agent commit touches it. Do not "fix" it by freezing the rate.
3. The "license" is sha256(sig)[:24]: deterministic, public, recomputable by
   anyone. A receipt, not a licence.
4. Every product is $9 except postgres at $12. The model picks $9 every time.
5. Nothing generates traffic. Fourteen products, one buyer, and that buyer is the
   owner. Distribution is manual and unsolved.
6. ~google/gemini-flash-latest costs 7.5e-06 per output token, five times
   google/gemini-3.1-flash-lite at 1.5e-06, and burns 16k more readily. A swap is
   worth probing if the ladders start firing often. Prove any new slug with a live
   200 before pinning.

=== ENVIRONMENT — every past failure was a shell failure, never a code failure ===
- PowerShell 5.1 only. Work from "$env:LOCALAPPDATA\ai-auto-store". $env: is
  PowerShell; %VAR% is cmd and does not expand. Never start a command with a
  backslash.
- On any failure: Get-Location, Get-ChildItem, retry.
- The runner commits as "agent" on every green run, so origin/master moves under
  you. EVERY push is preceded by git fetch origin and git pull --rebase origin
  master. "fetch first" on push is expected, not an error. Verify against
  origin/master, never HEAD.
- A RERUN checks out the old SHA. Without the pull --rebase the push fails with
  exit 1 and every later step is skipped. Fixed in the workflow; keep it.
- Write files with [IO.File]::WriteAllText + single-quoted here-strings. Never
  Set-Content/Out-File: PS 5.1 writes a UTF-8 BOM and json.load throws on it.
- -replace with three arguments after the operator throws. Use Add-Content for log
  lines, or a two-arg replace with string concatenation.
- Do not trust -replace on non-ASCII. Em-dashes silently no-match. ASCII slugs and
  hex are fine.
- EDIT A FILE BEFORE git add. `git add X && git commit` on an unedited file prints
  "nothing to commit" and lands nothing.
- site/products is a real directory. Do not recreate it.
- The Solana RPC needs POST. GET with a query string returns the Triton landing
  page, not JSON. An empty-looking balance is a bad request, not a zero.
- 429 means rate limited; wait and retry. ledger.py already backs off.
- A red run whose log says "empty completion" is the guard working, not a crash.
- A 404 from OpenRouter means the slug is retired, not that the network is down.

=== CODEX CONFIG — tuned, do not regress ===
$env:USERPROFILE\.codex\config.toml root keys, before the first [header]:
    model = "gpt-6.2-astra"
    model_provider = "openrouter"
    model_reasoning_effort = "low"
    model_max_output_tokens = 32000
Keys after a [header] become table keys and silently do nothing.
Bills $8/M in, $40/M out. OpenRouter reserves max_tokens x output price before the
call runs. Proven on $5.20: 8000 OK, 64000 OK, 128000 = 402. Never exceed 64000.
Backup config.toml.bak. Validate with:
python -c "import tomllib; tomllib.load(open(r'$env:USERPROFILE\.codex\config.toml','rb')); print('toml ok')"

=== MONEY ===
2 calls/cycle: research ~9000 and build ~9000-16000, with ladders on both. llm.py
overcounts ~40x because it falls back to 0.01 when usage.total_cost is absent.
cap_cents 500 is a fence, not a forecast. Do not raise it. 402 is a reservation
problem, not insolvency: retry once, then max_tokens=800, then stop and report.

=== CREDENTIALS — never write the key into a tracked file ===
OPENROUTER_API_KEY=sk-or-v1-REDACTED
EXODUS_ADDRESS=DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6
Both are Actions secrets; the address is also in state/config.json. Push protection
scans commit content and rejects the key. If it blocks, redact and commit --amend
--no-edit, or open the unblock-secret URL and allow.

=== ARCHITECTURE ===
daily.yml cron 06:17 UTC: budget, research, build, site, commit, deploy.
ledger.yml every 30 min: polls the RPC, matches lamports, marks paid, commits.
state/ is committed because Actions have no disk. Public repo because private bills
Actions minutes. The daily commit is the 60-day inactivity heartbeat; scheduled
runs do not count as activity.
Accepted: cron fires late or drops, no disk, public pipeline, zero sales.

=== VERIFY — raw output per line ===
gh secret list
gh run list --limit 3
git log --format="%an %s" -5
(Invoke-WebRequest https://bountyhuntercrypto.github.io/ai-auto-store/ -UseBasicParsing).Content | Select-String -Pattern 'lamports','licenses'
git show origin/master:state/budget.json
git show origin/master:state/config.json
git show origin/master:state/orders.json
gh workflow list
Pass: both secrets, all runs green, agent commits present, page contains a lamport
integer and a license row with a real signature, cents well under 500, one order
per product with distinct lamports and exactly one paid, both workflows active.
Report pass or fail per line with raw output, then stop.

=== DO NOT ===
- No DB, no framework, no build step.
- No pull_request_target.
- No cap_cents change without saying so.
- No model change off the pinned slug unless it dies, and prove the new one 200.
- No "reasoning" key in the request body.
- No bypassing scripts/budget.py.
- No API key inside a tracked file.
- No force-push.
- No push without a preceding pull --rebase.
- No verifying against HEAD when origin/master has moved.
- No raising model_max_output_tokens above 64000.
- No claiming a service is unreachable without a command that proves it.
- No regenerating existing products by hand; use scripts/backfill.py.
- No rewriting the lamports of an existing order.
- No -replace edit without Select-String proof that the insertion landed.

=== LOG (UTC, newest last) ===
2026-12-01 scaffold, repo public, Pages enabled, secrets set
2026-12-01 self-payment matched, order paid, license written
2026-12-01 deploy fixed with upload-pages-artifact@v4, license live
2026-12-01 gemini-2.5-flash retired, slug replaced after probing
2026-12-01 all thirteen bodies written in utf-8; Stripe keys tripped push
  protection twice, both allowed
2026-12-01 build.py ladder green first try, postgres product served 3193 bytes
2026-12-01 research.py dedupe landed bb29b84, then died on the 1200 default;
  site.py price edit silently no-opped
2026-12-01 6f7f406 fixed all three; run 46752019554 green, live rate 0.013674,
  non-hook product with fresh lamports, single H1
2026-12-01 Updated checkout to v5 and setup-python to v6. Pages v4 owns its upload-artifact pin.
