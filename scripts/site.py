import json, os
prods = json.load(open("state/products.json")) if os.path.exists("state/products.json") else []
cards = "".join(
    f'<article><h2>{p["title"]}</h2><p>${p["price_usd"]}</p>'
    f'<a href="products/{p["slug"]}.md">open</a></article>' for p in prods)
open("site/index.html", "w").write(
    '<!doctype html><meta charset=utf-8><title>store</title>'
    '<style>body{font:16px system-ui;max-width:40rem;margin:4rem auto}'
    'article{border-bottom:1px solid #ddd;padding:1rem 0}</style>'
    f'<h1>store</h1>{cards or "<p>nothing yet</p>"}')
