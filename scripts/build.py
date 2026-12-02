import json, os, re
from llm import ask

b = json.load(open("state/brief.json"))
title = b.get("title") or "Untitled developer tool"
buyer = b.get("buyer") or "a working developer"
sections = b.get("sections") or ["Overview", "Setup", "Usage", "Examples", "Checklist"]
slug = b.get("slug") or re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
price = b.get("price_usd") or 9

PROMPT = (f"Write the full product '{title}' for {buyer}. "
          f"Use exactly these sections: {', '.join(sections)}. "
          "Markdown, dense, no filler, no intro paragraph.")

def sanitise(text):
    text = re.sub(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
                  "-----BEGIN PRIVATE KEY----- ... -----END PRIVATE KEY-----", text, flags=re.S)
    text = re.sub(r"sk_live_[0-9A-Za-z]{16,}", "sk_live_EXAMPLE", text)
    text = re.sub(r"sk_test_[0-9A-Za-z]{16,}", "sk_test_EXAMPLE", text)
    text = re.sub(r"sk-or-v1-[0-9a-f]{40,}", "sk-or-v1-EXAMPLE", text)
    text = re.sub(r"github_pat_[A-Za-z0-9_]{40,}", "github_pat_EXAMPLE", text)
    text = re.sub(r"ghp_[A-Za-z0-9]{30,}", "ghp_EXAMPLE", text)
    text = re.sub(r"xox[baprs]-[0-9A-Za-z-]{10,}", "xoxb-EXAMPLE", text)
    text = re.sub(r"AIza[0-9A-Za-z_-]{30,}", "AIzaEXAMPLE", text)
    return text

body = ""
for budget in (9000, 16000, 16000):
    try:
        body = sanitise(ask(PROMPT, max_tokens=budget))
    except SystemExit as e:
        print(f"empty at {budget}: {e}")
        continue
    if len(body) >= 400:
        break
    print(f"short at {budget}: {len(body)} chars")

body = re.sub(r"\A\s*#\s+.*?\n", "", body, count=1)

if len(body) < 400:
    raise SystemExit(f"body too short after retries: {len(body)} chars")

os.makedirs("products", exist_ok=True)
open(f"products/{slug}.md", "w", encoding="utf-8").write(f"# {title}\n\n{body}\n")
meta = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
meta.append({"slug": slug, "title": title, "price_usd": price})
with open("state/buy.json", encoding="utf-8") as f:
    buy = json.load(f)
if slug not in buy:
    buy[slug] = ""
    with open("state/buy.json", "w", encoding="utf-8") as f:
        json.dump(buy, f, indent=2)
json.dump(meta, open("state/products.json", "w"), indent=2)
print(f"product ok ({len(body)} chars)")
