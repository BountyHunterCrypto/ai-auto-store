import json, os, re
from llm import ask

b = json.load(open("state/brief.json"))
body = ask(f"Write the full product '{b['title']}' for {b['buyer']}. "
           f"Use exactly these sections: {', '.join(b['sections'])}. "
           "Markdown, dense, no filler, no intro paragraph.", max_tokens=4000)

# keep example credentials below the push-protection threshold
body = re.sub(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
              "-----BEGIN PRIVATE KEY----- ... -----END PRIVATE KEY-----", body, flags=re.S)
body = re.sub(r"sk_live_[0-9A-Za-z]{16,}", "sk_live_EXAMPLE", body)
body = re.sub(r"sk_test_[0-9A-Za-z]{16,}", "sk_test_EXAMPLE", body)
body = re.sub(r"sk-or-v1-[0-9a-f]{40,}", "sk-or-v1-EXAMPLE", body)
body = re.sub(r"github_pat_[A-Za-z0-9_]{40,}", "github_pat_EXAMPLE", body)
body = re.sub(r"ghp_[A-Za-z0-9]{30,}", "ghp_EXAMPLE", body)
body = re.sub(r"xox[baprs]-[0-9A-Za-z-]{10,}", "xoxb-EXAMPLE", body)
body = re.sub(r"AIza[0-9A-Za-z_-]{30,}", "AIzaEXAMPLE", body)

if len(body) < 400:
    raise SystemExit(f"body too short: {len(body)} chars")
os.makedirs("products", exist_ok=True)
open(f"products/{b['slug']}.md", "w", encoding="utf-8").write(f"# {b['title']}\n\n{body}\n")
meta = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
meta.append({"slug": b["slug"], "title": b["title"], "price_usd": b["price_usd"]})
json.dump(meta, open("state/products.json", "w"), indent=2)
print(f"product ok ({len(body)} chars)")