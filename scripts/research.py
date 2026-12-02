import json, os, re
from llm import ask

NICHE = "developer tooling"
CATEGORIES = [
    "CLI configs", "agent and prompt kits", "migration scripts",
    "review checklists", "dotfile bundles", "shell snippets", "git hooks",
]

os.makedirs("state", exist_ok=True)
meta = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
existing = "\n".join(f"- {p['title']} ({p['slug']})" for p in meta) or "- none yet"
taken = {p["slug"] for p in meta}

PROMPT = (
    f"Niche: {NICHE}. The buyer is a working developer. Pick one narrow product "
    "that helps developers in their own work. It must be a single file AI can "
    "generate today.\n\n"
    f"Already published. Do NOT repeat these, and do not offer a near-variant of "
    f"any of them:\n{existing}\n\n"
    f"Choose from these categories, preferring the ones least represented above: "
    f"{', '.join(CATEGORIES)}. Avoid git hooks unless nothing else is left.\n\n"
    "Price between 2 and 4 USD inclusive; choose 2 or 3 unless the product is large. "
    "Reply as JSON only: "
    '{"slug":"kebab-case","title":"...","buyer":"...","price_usd":2,'
    '"sections":["...","..."]}')

brief = None
for budget in (9000, 16000, 16000):
    try:
        out = ask(PROMPT, max_tokens=budget)
    except SystemExit as e:
        print(f"empty at {budget}: {e}")
        continue
    m = re.search(r"\{.*\}", out, re.S)
    if not m:
        print(f"no json at {budget}: {out[:120]!r}")
        continue
    try:
        cand = json.loads(m.group(0))
    except Exception as e:
        print(f"bad json at {budget}: {e}")
        continue
    slug = cand.get("slug") or re.sub(r"[^a-z0-9]+", "-", str(cand.get("title", "")).lower()).strip("-")
    if not cand.get("title") or not slug:
        print(f"incomplete at {budget}")
        continue
    if slug in taken:
        print(f"duplicate slug {slug} at {budget}")
        continue
    cand["slug"] = slug
    cand.setdefault("buyer", "a working developer")
    cand.setdefault("price_usd", 2)
    cand.setdefault("sections", ["Overview", "Setup", "Usage", "Examples", "Checklist"])
    brief = cand
    break

if brief is None:
    raise SystemExit("research failed after retries")

json.dump(brief, open("state/brief.json", "w", encoding="utf-8"), indent=2)
print(f"brief ok: {brief['slug']}")