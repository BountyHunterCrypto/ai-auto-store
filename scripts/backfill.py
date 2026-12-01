import json, os
from llm import ask

meta = json.load(open("state/products.json"))
for p in meta:
    path = f"products/{p['slug']}.md"
    if os.path.exists(path) and len(open(path).read()) > 400:
        print(f"skip {p['slug']}")
        continue
    body = ask(f"Write the full product '{p['title']}' for a working developer. "
               "Markdown, dense, no filler, no intro paragraph. Cover setup, "
               "usage, and at least three worked examples.", max_tokens=4000)
    open(path, "w").write(f"# {p['title']}\n\n{body}\n")
    print(f"wrote {p['slug']} ({len(body)} chars)")