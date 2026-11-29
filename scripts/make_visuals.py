#!/usr/bin/env python3
"""Visual: --map --chart --heatmap --mosaic --banner --postcard --donut; tanpa flag = semua kecuali postcard.
Peta coverage memakai basemap gratis tanpa API key (Esri imagery / OSM)."""
import argparse, json, csv, random, urllib.request
from pathlib import Path
from datetime import datetime, timezone, timedelta, date as ddate
from PIL import Image, ImageDraw, ImageFont

A = Path("assets"); A.mkdir(exist_ok=True)
S = json.loads(Path("status.json").read_text(encoding="utf-8")) if Path("status.json").exists() else {"summary": {}, "streams": []}
WMO = {0: "Cerah", 1: "Cerah berawan", 2: "Berawan", 3: "Mendung", 45: "Kabut", 48: "Kabut beku",
       51: "Gerimis", 53: "Gerimis", 55: "Gerimis lebat", 61: "Hujan", 63: "Hujan", 65: "Hujan lebat",
       80: "Hujan lokal", 81: "Hujan lokal", 82: "Hujan lebat", 95: "Badai petir", 96: "Badai petir", 99: "Badai petir"}

def font(sz):
    try: return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", sz)
    except Exception: return ImageFont.load_default()

def placeholder(fn, text):
    im = Image.new("RGB", (640, 360), "#0b0f14"); d = ImageDraw.Draw(im)
    d.text((20, 150), text, fill="#8b98a5", font=font(20))
    d.text((20, 185), "akan terisi otomatis setelah data tersedia", fill="#556", font=font(14))
    im.save(A / fn)

def _plt():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt

def _daily():
    p = Path("data/uptime.csv"); day = {}
    if not p.exists(): return day
    with p.open(encoding="utf-8") as f:
        rd = csv.reader(f); next(rd, None)
        for r in rd:
            if len(r) == 8: d, o = r[0], r[5]
            elif len(r) == 7: d, o = r[0], r[4]
            else: continue
            try: o = int(o)
            except ValueError: continue
            if o not in (0, 1): continue
            a = day.setdefault(d, [0, 0]); a[1] += 1; a[0] += o
    return day

def weather():
    try:
        u = "https://api.open-meteo.com/v1/forecast?latitude=-2.99&longitude=104.75&current=temperature_2m,relative_humidity_2m,weather_code&timezone=Asia%2FJakarta"
        c = json.load(urllib.request.urlopen(u, timeout=15))["current"]
        aq = None
        try:
            ua = "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=-2.99&longitude=104.75&current=us_aqi&timezone=Asia%2FJakarta"
            aq = json.load(urllib.request.urlopen(ua, timeout=15))["current"]["us_aqi"]
        except Exception: pass
        return {"t": c.get("temperature_2m"), "rh": c.get("relative_humidity_2m"), "code": c.get("weather_code"), "aqi": aq}
    except Exception:
        return None

def aqi_cat(v):
    if v is None: return ""
    if v <= 50: return "Baik"
    if v <= 100: return "Sedang"
    if v <= 150: return "Tidak sehat (sensitif)"
    if v <= 200: return "Tidak sehat"
    if v <= 300: return "Sangat tidak sehat"
    return "Berbahaya"

def _basemap(ax):
    try:
        import contextily as cx
        # Urutan: citra satelit Esri (gelap, tanpa key) -> OSM -> Esri street
        sources = [cx.providers.Esri.WorldImagery,
                   cx.providers.OpenStreetMap.Mapnik,
                   cx.providers.Esri.WorldStreetMap]
        for src in sources:
            try:
                cx.add_basemap(ax, crs="EPSG:4326", source=src, zoom="auto")
                return True
            except Exception as e:
                print("[warn] basemap gagal:", getattr(src, "name", src), e)
        return False
    except Exception as e:
        print("[warn] contextily tidak tersedia:", e)
        return False

def _draw(pts, fn, title):
    plt = _plt()
    lons = [p[0] for p in pts]; lats = [p[1] for p in pts]
    fig, ax = plt.subplots(figsize=(10, 10), dpi=110)
    fig.patch.set_facecolor("#0b0f14"); ax.set_facecolor("#0b0f14")
    ax.scatter(lons, lats, c=["#22c55e" if p[2] else "#ef4444" for p in pts],
               s=45, edgecolors="white", linewidths=.6, zorder=5)
    pad = 0.05
    ax.set_xlim(min(lons) - pad, max(lons) + pad)
    ax.set_ylim(min(lats) - pad, max(lats) + pad)
    if _basemap(ax):
        ax.set_xticks([]); ax.set_yticks([])
    else:
        ax.tick_params(colors="white"); ax.grid(alpha=.2)
    ax.set_title(title, color="white")
    for sp in ax.spines.values(): sp.set_color("#333")
    fig.text(0.01, 0.01, "© OpenStreetMap contributors · © Esri · imagery & tiles penyedia terkait", color="#777", fontsize=6)
    fig.savefig(A / fn, bbox_inches="tight"); plt.close(fig)

def pmap():
    pts = [(s["lng"], s["lat"], s["ok"]) for s in S["streams"] if s.get("lat") and s.get("lng")]
    if not pts:
        placeholder("map.png", "Peta menunggu data koordinat"); placeholder("map-kota.png", "Peta kota menunggu data"); return
    _draw(pts, "map.png", "Coverage CCTV Palembang & Ruas Tol")
    city = [(s["lng"], s["lat"], s["ok"]) for s in S["streams"]
            if s.get("lat") and s.get("lng") and s["key"].startswith("plb-")]
    if city: _draw(city, "map-kota.png", "Coverage CCTV Kota Palembang")

def chart():
    plt = _plt(); day = _daily(); ks = sorted(day)[-30:]
    if not ks: placeholder("uptime.png", "Grafik menunggu data uptime"); return
    fig, ax = plt.subplots(figsize=(9, 3.5), dpi=110); fig.patch.set_facecolor("#0b0f14"); ax.set_facecolor("#0b0f14")
    ax.plot(ks, [day[k][0] for k in ks], color="#22c55e", marker="o"); ax.tick_params(colors="white", axis="x", rotation=90, labelsize=6)
    ax.set_title("Kamera live per hari", color="white"); ax.grid(alpha=.2)
    for sp in ax.spines.values(): sp.set_color("#333")
    fig.savefig(A / "uptime.png", bbox_inches="tight"); plt.close(fig)

def heatmap():
    plt = _plt(); import numpy as np
    day = _daily()
    if not day: placeholder("heatmap.png", "Heatmap menunggu data"); return
    cells = {}
    for dstr, (live, tot) in day.items():
        try: d = ddate.fromisoformat(dstr)
        except ValueError: continue
        cells[d] = (live / tot) if tot else 0
    if not cells: placeholder("heatmap.png", "Heatmap menunggu data"); return
    start = min(cells) - timedelta(days=min(cells).weekday())
    nw = (max(cells) - start).days // 7 + 1
    MAT = np.full((7, nw), np.nan)
    for d, r in cells.items(): MAT[d.weekday(), (d - start).days // 7] = r
    fig, ax = plt.subplots(figsize=(nw * 0.32 + 2, 3.2), dpi=110); fig.patch.set_facecolor("#0b0f14")
    im = ax.imshow(MAT, cmap="RdYlGn", aspect="auto", vmin=0, vmax=1)
    ax.set_yticks(range(7)); ax.set_yticklabels(["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"], color="white", fontsize=7)
    ax.set_xticks([]); ax.set_title("Kalender uptime harian (hijau = sehat)", color="white", fontsize=10)
    fig.colorbar(im, ax=ax, fraction=0.02)
    fig.savefig(A / "heatmap.png", bbox_inches="tight"); plt.close(fig)

def donut():
    plt = _plt()
    st = S.get("streams", [])
    if not st: placeholder("donut.png", "Donut menunggu data"); return
    def mean(pred):
        v = [s.get("uptime_pct", 100) for s in st if pred(s)]
        return round(sum(v) / len(v)) if v else None
    sets = [("Overall", lambda s: True), ("Kota Palembang", lambda s: s["key"].startswith("plb-")),
            ("Tol Palindra", lambda s: s.get("group") == "Tol Palindra"), ("Tol Lampung", lambda s: s.get("group") == "Tol Lampung")]
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.2), dpi=110); fig.patch.set_facecolor("#0b0f14")
    for ax, (lab, pred) in zip(axes, sets):
        v = mean(pred); ax.set_facecolor("#0b0f14")
        if v is None:
            ax.text(0.5, 0.5, "—", ha="center", va="center", color="white"); ax.axis("off"); ax.set_title(lab, color="white", fontsize=9); continue
        ax.pie([v, 100 - v], colors=["#22c55e", "#2a3440"], startangle=90, counterclock=False, wedgeprops=dict(width=0.35))
        ax.text(0, 0, f"{v}%", ha="center", va="center", color="white", fontsize=14)
        ax.set_title(lab, color="white", fontsize=9)
    fig.savefig(A / "donut.png", bbox_inches="tight"); plt.close(fig)

def mosaic():
    th = sorted(Path("thumbs").glob("*.jpg"))[:64]
    if not th: placeholder("mosaic.jpg", "Mosaic menunggu thumbnail"); return
    cols = 8; tw, thh = 160, 90; rows = (len(th) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * thh), "#0b0f14")
    for i, t in enumerate(th):
        try:
            im = Image.open(t).convert("RGB").resize((tw, thh)); canvas.paste(im, ((i % cols) * tw, (i // cols) * thh))
        except Exception: pass
    canvas.save(A / "mosaic.jpg", quality=85)

def banner():
    s = S.get("summary", {}); im = Image.new("RGB", (1280, 640), "#0b0f14"); d = ImageDraw.Draw(im)
    d.text((60, 200), "Palembang CCTV Streams", fill="white", font=font(64))
    d.text((60, 300), f"{s.get('live',0)}/{s.get('total',0)} kamera live - auto-update harian", fill="#22c55e", font=font(32))
    d.text((60, 360), "HLS stabil - open data - unofficial", fill="#8b98a5", font=font(24))
    im.save(A / "banner.png")

def postcard():
    th = sorted(Path("thumbs").glob("*.jpg"))
    if not th: placeholder("postcard.jpg", "Postcard menunggu thumbnail"); return
    t = random.choice(th); im = Image.open(t).convert("RGB").resize((640, 360)); d = ImageDraw.Draw(im)
    wib = datetime.now(timezone(timedelta(hours=7))).strftime("%d %b %Y %H:%M WIB")
    d.rectangle([0, 320, 640, 360], fill="#000000cc"); d.text((12, 330), f"Postcard {wib}", fill="white", font=font(20))
    w = weather()
    if w:
        desc = WMO.get(w.get("code"), "—")
        aq = w.get("aqi"); aqs = f" · AQI {aq} ({aqi_cat(aq)})" if aq is not None else ""
        txt = f"{w.get('t')}°C · {desc} · RH {w.get('rh')}%{aqs}"
        d.rectangle([0, 0, 640, 40], fill="#000000cc"); d.text((12, 10), txt, fill="white", font=font(16))
    im.save(A / "postcard.jpg", quality=88)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for f in ("map", "chart", "mosaic", "banner", "postcard", "heatmap", "donut"): ap.add_argument(f"--{f}", action="store_true")
    a = ap.parse_args()
    if a.postcard: postcard()
    elif a.map: pmap()
    elif a.chart: chart()
    elif a.mosaic: mosaic()
    elif a.banner: banner()
    elif a.heatmap: heatmap()
    elif a.donut: donut()
    else: pmap(); chart(); heatmap(); donut(); mosaic(); banner()
    print("[✓] visuals selesai")
