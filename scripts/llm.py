import json, os, requests

MODEL = "google/gemini-2.5-flash"

def ask(prompt, max_tokens=1200):
    r = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
        json={"model": MODEL, "max_tokens": max_tokens,
              "reasoning": {"effort": "low"},
              "messages": [{"role": "user", "content": prompt}]},
        timeout=120)
    r.raise_for_status()
    j = r.json()
    try:
        b = json.load(open("state/budget.json"))
        b["cents"] += int(round(j.get("usage", {}).get("total_cost", 0.01) * 100))
        json.dump(b, open("state/budget.json", "w"))
    except Exception:
        pass
    ch = j["choices"][0]
    content = (ch.get("message", {}).get("content") or "").strip()
    if not content:
        raise SystemExit(f"empty completion, finish_reason={ch.get('finish_reason')} max_tokens={max_tokens}")
    return content