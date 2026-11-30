#!/usr/bin/env python3
"""AI: caption & tag scene (CLIP), deteksi frame beku/blank, anomaly detection (IsolationForest),
insight LLM (GitHub Models), terjemahan README (GitHub Models). Output: data/ai.json, AI.md, ai_insight.txt, README.en.md."""
import os, json, hashlib, urllib.request
from pathlib import Path
from datetime import datetime, timezone, timedelta
import numpy as np
from PIL import Image

GROUPS = {
    "time": ["a daytime photo", "a nighttime photo"],
    "traffic": ["a busy road with many vehicles", "an empty road with no vehicles"],
    "weather": ["clear weather", "rainy weather"],
    "place": ["a highway toll gate", "a city intersection", "a street road", "a building or parking area"],
}
IDMAP = {
    "time": ["siang", "malam"],
    "traffic": ["ramai", "sepi"],
    "weather": ["cerah", "hujan"],
    "place": ["gerbang tol", "persimpangan", "jalan raya", "gedung/parkir"],
}

def load(p, d):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception: return d

def clip_tags(im, model, proc, torch):
    out = {}
    for cat, labels in GROUPS.items():
        inp = proc(text=labels, images=im, return_tensors="pt", padding=True)
        with torch.no_grad(): o = model(**inp)
        idx = int(o.logits_per_image.softmax(dim=1)[0].argmax())
        out[cat] = IDMAP[cat][idx]
    return out

def llm(prompt, system, max_tokens=300):
    tok = os.environ.get("GITHUB_TOKEN")
    if not tok: return None
    body = {"model": "gpt-4o-mini", "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    req = urllib.request.Request("https://models.github.ai/inference/chat/completions",
        data=json.dumps(body).encode(), headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=90))["choices"][0]["message"]["content"]
    except Exception as e:
        print("[warn] LLM gagal:", e); return None

def main():
    import torch
    from transformers import CLIPModel, CLIPProcessor
    from sklearn.ensemble import IsolationForest
    model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
    proc = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")

    status = load("status.json", {"summary": {}, "streams": []})
    prev = load("ai/prev_hashes.json", {})
    hashes, ai = {}, {}
    for s in status["streams"]:
        k = s["key"]; p = Path("thumbs") / f"{k}.jpg"
        rec = {"caption": "", "tags": {}, "blank": False, "frozen": False}
        if p.exists():
            b = p.read_bytes(); h = hashlib.sha256(b).hexdigest(); hashes[k] = h
            rec["frozen"] = (prev.get(k) == h)
            im = Image.open(p).convert("RGB")
            a = np.asarray(im, dtype=float)
            rec["blank"] = bool(a.std() < 8 or a.mean() < 10 or a.mean() > 245)
            if not rec["blank"]:
                rec["tags"] = clip_tags(im, model, proc, torch)
                t = rec["tags"]
                rec["caption"] = f"{s['name']}: {t.get('place','')}, {t.get('time','')}, {t.get('traffic','')}, {t.get('weather','')}."
        ai[k] = rec
    Path("ai").mkdir(exist_ok=True)
    Path("ai/prev_hashes.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")

    # Anomaly detection pada pola online 14 hari
    import csv
    per = {}
    p = Path("data/uptime.csv")
    if p.exists():
        cut = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%d")
        with p.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("date_utc", "") < cut: continue
                k = r.get("key", ""); d = r["date_utc"]
                try: o = int(r.get("online", 0))
                except ValueError: continue
                a = per.setdefault(k, {}); a[d] = a.get(d, 0) + o
    keys = sorted(per)
    anom = {}
    if len(keys) >= 5:
        days = sorted({d for v in per.values() for d in v})[-14:]
        X = np.array([[per[k].get(d, 0) for d in days] for k in keys], dtype=float)
        X = X / np.maximum(X.max(axis=1, keepdims=True), 1)
        iso = IsolationForest(n_estimators=100, contamination=0.1, random_state=0).fit(X)
        pred = iso.predict(X); score = iso.decision_function(X)
        for k, pr, sc in zip(keys, pred, score): anom[k] = {"anomaly": bool(pr == -1), "score": round(float(sc), 3)}
    for k in ai: ai[k].update(anom.get(k, {"anomaly": False, "score": 0}))
    Path("data/ai.json").write_text(json.dumps(ai, indent=2, ensure_ascii=False), encoding="utf-8")

    # Insight LLM
    sm = status.get("summary", {})
    nblank = sum(1 for v in ai.values() if v["blank"]); nfroz = sum(1 for v in ai.values() if v["frozen"])
    nanom = sum(1 for v in ai.values() if v.get("anomaly"))
    stats = f"Total {sm.get('total',0)} kamera, live {sm.get('live',0)}, offline {sm.get('offline',0)}. Frame blank {nblank}, beku {nfroz}, anomali {nanom}."
    insight = llm(stats + " Tulis insight 2-3 kalimat untuk laporan harian CCTV Palembang.", "Kamu analis data CCTV. Jawab ringkas, bahasa Indonesia.") \
        or f"{stats} Pantau kamera ber-flag anomali untuk verifikasi manual."
    Path("ai_insight.txt").write_text(insight + "\n", encoding="utf-8")

    # AI.md
    L = [f"# 🤖 AI Analysis — {datetime.now(timezone.utc).strftime('%d %b %Y %H:%M UTC')}", "", "## Insight", insight, "",
         "## Flag", f"- Frame blank: {nblank} · beku: {nfroz} · anomali: {nanom}", "",
         "| Kamera | Caption | Tag | Flag |", "|---|---|---|---|"]
    for s in status["streams"]:
        v = ai.get(s["key"], {}); t = v.get("tags", {})
        flags = ", ".join([x for x, on in [("blank", v.get("blank")), ("beku", v.get("frozen")), ("anomali", v.get("anomaly"))] if on]) or "—"
        tagstr = ", ".join(t.values()) or "—"
        L.append(f"| {s['name']} | {v.get('caption','—')} | {tagstr} | {flags} |")
    Path("AI.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # Terjemahan README
    rp = Path("README.md")
    if rp.exists():
        src = rp.read_text(encoding="utf-8")[:6000]
        en = llm(src, "Translate this GitHub README to English. Preserve markdown structure, links, and code blocks exactly. Output only the translated markdown.", max_tokens=2500)
        if en: Path("README.en.md").write_text(en + "\n", encoding="utf-8")
    print("[✓] AI analysis selesai")

if __name__ == "__main__":
    main()
