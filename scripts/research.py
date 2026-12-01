import json, re, os
from llm import ask
os.makedirs("state", exist_ok=True)
out = ask("Pick one narrow digital product that a solo dev could sell as a file "
          "and that AI can generate today. Reply as JSON only: "
          '{"slug":"kebab-case","title":"...","buyer":"...","price_usd":9,'
          '"sections":["...","..."]}')
m = re.search(r"\{.*\}", out, re.S)
json.dump(json.loads(m.group(0)), open("state/brief.json", "w"), indent=2)
print("brief ok")
