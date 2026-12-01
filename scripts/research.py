import json, os, re
from llm import ask

NICHE = "developer tooling"
CATEGORIES = [
    "CLI configs", "agent and prompt kits", "migration scripts",
    "review checklists", "dotfile bundles", "shell snippets", "git hooks",
]

os.makedirs("state", exist_ok=True)
meta = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
existing = "\n".join(f"- {p['title']}" for p in meta) or "- none yet"

out = ask(
    f"Niche: {NICHE}. The buyer is a working developer. Pick one narrow product "
    "that helps developers in their own work. It must be a single file AI can "
    "generate today.\n\n"
    f"Already published. Do NOT repeat these, and do not offer a near-variant of "
    f"any of them:\n{existing}\n\n"
    f"Choose from these categories, preferring the ones least represented above: "
    f"{', '.join(CATEGORIES)}. Avoid git hooks unless nothing else is left.\n\n"
    "Reply as JSON only: "
    '{"slug":"kebab-case","title":"...","buyer":"...","price_usd":9,'
    '"sections":["...","..."]}')
m = re.search(r"\{.*\}", out, re.S)
json.dump(json.loads(m.group(0)), open("state/brief.json", "w"), indent=2)
print("brief ok")