import os, requests, sys
H = {"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]}
for slug in sys.argv[1:]:
    r = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=H,
        json={"model": slug, "max_tokens": 60,
              "messages": [{"role": "user", "content": "say ok and nothing else"}]}, timeout=60)
    print(slug, r.status_code, r.text[:200].replace("\n", " "))