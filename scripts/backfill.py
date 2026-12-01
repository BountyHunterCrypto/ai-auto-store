import json, os, time
from llm import ask

meta = json.load(open("state/products.json"))
for p in meta:
    path = f"products/{p['slug']}.md"
    if os.path.exists(path) and len(open(path, encoding="utf-8").read()) > 400:
        print(f"skip {p['slug']}")
        continue
    prompt = (f"Write the full product '{p['title']}' for a working developer. "
              "Markdown, dense, no filler, no intro paragraph. Cover setup, "
              "usage, and at least three worked examples.")
    for attempt in (1, 2):
        try:
            body = ask(prompt, max_tokens=9000)
            open(path, "w", encoding="utf-8").write(f"# {p['title']}\n\n{body}\n")
            print(f"wrote {p['slug']} ({len(body)} chars)")
            break
        except SystemExit as e:
            print(f"retry {p['slug']} attempt {attempt}: {e}")
            time.sleep(2)
    else:
        print(f"GAVE UP {p['slug']}")