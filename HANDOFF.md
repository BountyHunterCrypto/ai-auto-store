# HANDOFF â€” ai-auto-store â€” RESUME

Read once, then work the first unchecked STATUS box. Do not summarise this back.
Do not re-plan. Do not ask permission for anything listed.

MODE: authenticated shell, execute. Never say "I can't accept credentials".

OWNER: BountyHunterCrypto. Windows 11, PowerShell 5.1, Codex CLI.
Repo BountyHunterCrypto/ai-auto-store, PUBLIC, branch master. Niche: developer
tooling. Exodus holds a Solana receive address only; the job never touches it.

=== WHERE THIS IS ===
THE LOOP IS PROVEN. SETTLEMENT IS PROVEN. DEPLOY IS PROVEN. Do not re-prove.

Self-payment of 122400000 lamports matched order 0. Balance 200000000 ->
199993650, a fee-only drop of exactly 6350. Order paid with signature
1SoHXAWtZHkpXakbJJCmUpNPtKD4yUCDXTmFsfZFrFFoo8FGNLhhnWxS9e6GAkG2939CRuZgWrB5HUqwbxBCUTX
and license 4e004ffcd858070e41ccf249, both rendered in the live licenses table
at https://bountyhuntercrypto.github.io/ai-auto-store/ . Nine other orders open
with distinct lamports. No collision, no false match.

Pages artifact handoff broke on 46737328145 (No artifacts named github-pages)
and was fixed by bumping upload-pages-artifact@v3 -> @v4 (474aef5). Green first
try. The rerun of the failed run died at the push instead, because a rerun
checks out the old SHA and origin had moved; fixed by a pull --rebase before
push in the workflow.

Empty product bodies are fixed: llm.py now returns a guarded string and build.py
asks for 4000 tokens with reasoning effort low. All ten existing products were
backfilled.

=== CORE MECHANIC â€” read before anything ===
No checkout, no processor. A sale is a transfer into state/config.json's address
whose lamport amount equals an open order's lamport amount exactly. Money in the
address does nothing; only the right number matches. ledger.py requires
info.destination == addr AND info.lamports in the open-order set. The address is
the owner's own wallet, so tests are self-transfers: balance drops by the amount
plus fee, then the amount returns, netting a fee-only drop.

=== ENVIRONMENT â€” every past failure was a shell failure, never a code failure ===
- PowerShell 5.1 only. "$env:LOCALAPPDATA\ai-auto-store". $env: is PowerShell,
  %VAR% is cmd and does not expand. Never start a command with a backslash.
- On any failure: Get-Location, Get-ChildItem, retry.
- The runner commits as "agent" every green run, so origin/master moves under
  you. EVERY push is preceded by git fetch origin and git pull --rebase origin
  master. "fetch first" on push is expected, not an error. Verify against
  origin/master, never HEAD.
- A RERUN of a workflow checks out the old SHA. Without a pull --rebase the push
  step fails with exit 1 and skips every later step. That is now fixed in the
  workflow; keep it.
- Write files with [IO.File]::WriteAllText + single-quoted here-strings. Never
  Set-Content/Out-File: PS 5.1 writes a UTF-8 BOM and json.load throws on it.
- Do not trust -replace on non-ASCII. Em-dashes silently no-match. Full
  here-string rewrites, verify with Select-String.
- EDIT A FILE BEFORE git add. `git add X && git commit` on an unedited file
  prints "nothing to commit" and lands nothing.
- site/products is a real directory. Do not recreate it.
- The Solana RPC needs POST. GET with a query string returns the Triton landing
  page, not JSON. An empty-looking balance is a bad request, not a zero.
- 429 means rate limited; wait and retry. ledger.py already backs off.

=== CODEX CONFIG â€” tuned, do not regress ===
$env:USERPROFILE\.codex\config.toml root keys, before the first [header]:
    model = "gpt-6.2-astra"
    model_provider = "openrouter"
    model_reasoning_effort = "low"
    model_max_output_tokens = 32000
Keys after a [header] become table keys and silently do nothing.
Bills $8/M in, $40/M out. OpenRouter reserves max_tokens x output price before
the call runs. Proven on $5.20: 8000 OK, 64000 OK, 128000 = 402. Never exceed
64000. Backup: config.toml.bak. Validate with:
python -c "import tomllib; tomllib.load(open(r'$env:USERPROFILE\.codex\config.toml','rb')); print('toml ok')"

=== MONEY ===
2 calls/cycle on google/gemini-2.5-flash, now ~1200 and ~4000 max_tokens.
llm.py overcounts ~40x because it falls back to 0.01 when usage.total_cost is
absent. cap_cents 500 is a fence, not a forecast. Do not raise it. Do not change
the model; request parameters are fine. 402 is a reservation problem: retry once,
then max_tokens=800, then stop.

=== CREDENTIALS â€” never write the key into a tracked file ===
OPENROUTER_API_KEY=sk-or-v1-REDACTED
EXODUS_ADDRESS=DnC6VP3v1PHaEZkPqBrs1fxabSMYiZvyG78eHgxVhQm6

Both are Actions secrets; the address is also in state/config.json. Push
protection scans commit content and rejects the key. This file keeps it as
sk-or-v1-REDACTED.

=== ARCHITECTURE ===
daily.yml cron 06:17 UTC: budget, research, build, site, commit, deploy.
ledger.yml every 30 min: polls the RPC, matches lamports, marks paid, commits.
state/ is committed because Actions have no disk. Public repo because private
bills Actions minutes. The daily commit is the 60-day inactivity heartbeat;
scheduled runs do not count as activity.
Accepted: cron fires late or drops, no disk, public pipeline, zero sales.

=== STATUS â€” one box per commit ===
[x] Repo public, Pages enabled, secrets set, SOL settlement code live
[x] site.py prints exact lamport integers beside the approximate SOL figure
[x] research.py pinned to dev tooling by full rewrite
[x] README buying step says exact lamport integer
[x] Address funded, self-payment sent, ledger matched it
[x] Order paid with sig and license, rendered live on the page
[x] Deploy fixed: upload-pages-artifact@v4
[x] Empty bodies fixed and backfilled
[ ] Dedupe research.py (five git-hook products in a row)
[ ] Fetch sol_per_usd instead of typing it
[ ] Seed some traffic: one post per day, manual

=== KNOWN DEFECTS ===
1. HIGHEST VALUE. Research repeats hard: five near-identical git-hook products
   (122400005 through 122400009). Half the catalogue is one idea. Pass the
   existing slugs into the prompt as a do-not-repeat list, and name the
   categories to rotate through.
2. ledger.py computes int(round(price_usd * sol_per_usd * 1e9)) + i. Index 0
   carries no offset, so only 1..n do. Collides if a same-priced product ever
   lands on index 0 again.
3. sol_per_usd 0.0136 assumes SOL ~$73.60 and drifts. Should be fetched.
4. The "license" is sha256(sig)[:24]: deterministic, public, recomputable by
   anyone. A receipt, not a licence.
5. Every product is $9. The model picks that every time. Real price research is
   still absent.

=== VERIFY â€” raw output per line ===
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
- No model change off google/gemini-2.5-flash in scripts/llm.py.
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
2026-12-01 empty bodies fixed and backfilled, push made rerun-safe