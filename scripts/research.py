import json, re, os
from llm import ask

NICHE = "developer tooling"

os.makedirs("state", exist_ok=True)
out = ask(
    f"Niche: {NICHE}. The buyer is a working developer. Pick one narrow product "
    "that helps developers in their own work: CLI configs, agent and prompt kits, "
    "migration scripts, review checklists, dotfile bundles, shell snippets, git "
    "hooks. Not freelance admin, not business templates. It must be a file AI can "
    "generate today. Reply as JSON only: "
    '{"slug":"kebab-case","title":"...","buyer":"...","price_usd":9,'
    '"sections":["...","..."]}')
m = re.search(r"\{.*\}", out, re.S)
json.dump(json.loads(m.group(0)), open("state/brief.json", "w"), indent=2)
print("brief ok")