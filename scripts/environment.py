#!/usr/bin/env python3
"""Estimasi lingkungan dari thumbnail (heuristik, bukan sensor resmi): banjir, kabut asap, hujan, lampu mati.
Juga mengarsipkan thumbnail mingguan untuk then-vs-now. Output: data/env.json, ENV.md, data/thumbs-archive/."""
import json, shutil, urllib.request
from pathlib import Path
from datetime import datetime, timezone, timedelta
import numpy as np
from PIL import Image

A = Path("data"); A.mkdir(exist_ok=True)
AR = A / "thumbs-archive"; AR.mkdir(exist_ok=True)
RIVER = ("musi", "sekanak", "bendung", "kali", "sungai", "banjir", "air", "jembatan")

def load(p, d):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception: return d

def lum(a): return (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])

def main():
    status = load("status.json", {"streams": []})
    prev = load(A / "env-history.json", {})
    today = datetime.now(timezone(timedelta(hours=7)))
    date = today.strftime("%Y-%m-%d")
    night = today.hour >= 18 or today.hour < 5
    wx = None
    try:
        wx = json.load(urllib.request.urlopen("https://api.open-meteo.com/v1/forecast?latitude=-2.99&longitude=104.75&current=weather_code,precipitation&timezone=Asia%2FJakarta", timeout=15))["current"]
    except Exception: pass
    raining_api = bool(wx and (wx.get("precipitation", 0) > 0 or wx.get("weather_code", 0) in (51, 53, 55, 61, 63, 65, 80, 81, 82, 95, 96, 99)))

    env, hist = {}, {}
    for s in status["streams"]:
        k = s["key"]; p = Path("thumbs") / (k + ".jpg")
        rec = {"flood": 0.0, "haze": 0.0, "rain": 0.0, "night_dark": 0.0, "flags": []}
        if p.exists():
            im = Image.open(p).convert("RGB").resize((160, 90))
            a = np.asarray(im, dtype=float) / 255.0
            L = lum(a); mean = L.mean(); std = L.std()
            sat = (a.max(axis=2) - a.min(axis=2)).mean()
            lower = a[45:, :, :]
            water = ((lower[..., 2] > lower[..., 0]) & (lower[..., 1] > lower[..., 0] * 0.8)).mean()
            smooth = 1.0 - min(1.0, lower.std() * 4)
            name = (s.get("name", "") + " " + s.get("group", "")).lower()
            near_water = any(w in name for w in RIVER)
            rec["flood"] = round(float(water * smooth * (1.0 if near_water else 0.4)), 3)
            rec["haze"] = round(float(max(0.0, min(1.0, (0.35 - std) * 3 + (0.25 - sat) * 2 + (mean - 0.45)))), 3)
            rec["rain"] = round(float(max(0.0, min(1.0, (0.3 - sat) * 2 + (std - 0.18) * 2 + (0.5 if raining_api else 0)))), 3)
            rec["night_dark"] = round(float(max(0.0, min(1.0, (0.12 - mean) * 8))), 3) if night else 0.0
            old = prev.get(k, {})
            if rec["flood"] > 0.45 and rec["flood"] > old.get("flood", 0) + 0.15: rec["flags"].append("banjir-naik")
            if rec["haze"] > 0.5: rec["flags"].append("kabut-asap")
            if rec["rain"] > 0.55: rec["flags"].append("hujan")
            if night and rec["night_dark"] > 0.6 and old.get("night_dark", 0) < 0.3: rec["flags"].append("lampu-mati")
            # arsip thumbnail
            d = AR / date; d.mkdir(exist_ok=True)
            shutil.copyfile(p, d / (k + ".jpg"))
        env[k] = rec; hist[k] = {x: rec[x] for x in ("flood", "haze", "rain", "night_dark")}
    # indeks arsip
    idx = {}
    for d in sorted(AR.iterdir()):
        if d.is_dir():
            for f in d.glob("*.jpg"): idx.setdefault(f.stem, []).append(d.name)
    (A / "thumbs-archive" / "index.json").write_text(json.dumps(idx, indent=2), encoding="utf-8")
    # pangkas arsip > 8 minggu
    dates = sorted({d.name for d in AR.iterdir() if d.is_dir()})
    for old in dates[:-8]: shutil.rmtree(AR / old, ignore_errors=True)
    (A / "env.json").write_text(json.dumps(env, indent=2), encoding="utf-8")
    (A / "env-history.json").write_text(json.dumps(hist, indent=2), encoding="utf-8")
    L = ["# 🌦️ Environment Watch — " + today.strftime("%d %b %Y %H:%M WIB"), "",
         "_Estimasi heuristik dari thumbnail, bukan sensor resmi. Untuk verifikasi silang._", "",
         "| Kamera | Banjir | Kabut | Hujan | Malam gelap | Flag |", "|---|---|---|---|---|---|"]
    for s in status["streams"]:
        r = env.get(s["key"], {})
        L.append("| " + s["name"] + " | " + str(r.get("flood", 0)) + " | " + str(r.get("haze", 0)) + " | " + str(r.get("rain", 0)) + " | " + str(r.get("night_dark", 0)) + " | " + (", ".join(r.get("flags", [])) or "—") + " |")
    Path("ENV.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("[✓] environment + arsip thumbnail")

if __name__ == "__main__":
    main()
