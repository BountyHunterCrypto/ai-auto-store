import json, os
from llm import ask

b = json.load(open("state/brief.json"))
body = ask(f"Write the full product '{b['title']}' for {b['buyer']}. "
           f"Use exactly these sections: {', '.join(b['sections'])}. "
           "Markdown, dense, no filler, no intro paragraph.", max_tokens=4000)
if len(body) < 400:
    raise SystemExit(f"body too short: {len(body)} chars")
os.makedirs("products", exist_ok=True)
open(f"products/{b['slug']}.md", "w").write(f"# {b['title']}\n\n{body}\n")
meta = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
meta.append({"slug": b["slug"], "title": b["title"], "price_usd": b["price_usd"]})
json.dump(meta, open("state/products.json", "w"), indent=2)
print(f"product ok ({len(body)} chars)")