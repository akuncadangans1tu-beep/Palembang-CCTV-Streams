#!/usr/bin/env python3
"""Cuaca lengkap: arsip, korelasi uptime, monsoon, anomali iklim, rain-gauge kamera, flood risk,
haze, health, golden hour, alert CAP, trigger postcard. Output: data/weather.json, weather.csv,
alerts.json, WEATHER.md, climate_normals.json."""
import json, csv, math, urllib.request, statistics
from pathlib import Path
from datetime import datetime, timezone, timedelta
import numpy as np
from PIL import Image

D = Path("data"); D.mkdir(exist_ok=True)
LAT, LON = -2.99, 104.75
TZ = "Asia%2FJakarta"
WMO = {0: "Cerah", 1: "Cerah berawan", 2: "Berawan", 3: "Mendung", 45: "Kabut", 48: "Kabut beku", 51: "Gerimis", 53: "Gerimis", 55: "Gerimis lebat", 61: "Hujan", 63: "Hujan", 65: "Hujan lebat", 71: "Salju", 80: "Hujan lokal", 81: "Hujan lokal", 82: "Hujan lebat", 95: "Badai petir", 96: "Badai petir", 99: "Badai petir"}
RIVER = ("musi", "sekanak", "bendung", "kali", "sungai", "banjir", "air")

def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "palembang-cctv-weather/1.0"}), timeout=30))

def load(p, d):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception: return d

def heat_index_c(t, rh):
    tf = t * 9 / 5 + 32
    if tf < 80: return t
    hi = -42.379 + 2.04901523 * tf + 10.14333127 * rh - 0.22475541 * tf * rh - 0.00683783 * tf * tf - 0.05481717 * rh * rh + 0.00122874 * tf * tf * rh + 0.00085282 * tf * rh * rh - 0.00000199 * tf * tf * rh * rh
    return (hi - 32) * 5 / 9

def main():
    now = datetime.now(timezone(timedelta(hours=7)))
    fc = get(f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,cloud_cover,pressure_msl,wind_speed_10m,wind_gusts_10m,is_day&hourly=temperature_2m,precipitation_probability,precipitation,weather_code,visibility&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,weather_code,sunrise,sunset,uv_index_max&timezone={TZ}&forecast_days=7")
    aq = get(f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={LAT}&longitude={LON}&current=us_aqi,pm2_5,pm10,dust,uv_index&timezone={TZ}")
    cur = fc["current"]; hr = fc["hourly"]; dl = fc["daily"]; aqc = aq["current"]
    i0 = 0
    hourly = [{"t": hr["time"][i], "temp": hr["temperature_2m"][i], "prob": hr["precipitation_probability"][i], "precip": hr["precipitation"][i], "code": hr["weather_code"][i], "vis": hr["visibility"][i]} for i in range(i0, min(i0 + 24, len(hr["time"])))]
    daily = [{"date": dl["time"][i], "tmax": dl["temperature_2m_max"][i], "tmin": dl["temperature_2m_min"][i], "rain": dl["precipitation_sum"][i], "prob": dl["precipitation_probability_max"][i], "code": dl["weather_code"][i], "sunrise": dl["sunrise"][i], "sunset": dl["sunset"][i], "uv": dl["uv_index_max"][i]} for i in range(len(dl["time"]))]
    vis = hourly[0]["vis"] if hourly else 10000
    current = {"temp": cur["temperature_2m"], "feels": cur["apparent_temperature"], "rh": cur["relative_humidity_2m"], "wind": cur["wind_speed_10m"], "gust": cur["wind_gusts_10m"], "precip": cur["precipitation"], "code": cur["weather_code"], "desc": WMO.get(cur["weather_code"], "—"), "cloud": cur["cloud_cover"], "pressure": cur["pressure_msl"], "is_day": cur["is_day"], "uv": aqc.get("uv_index"), "aqi": aqc.get("us_aqi"), "pm25": aqc.get("pm2_5"), "pm10": aqc.get("pm10"), "dust": aqc.get("dust"), "visibility": vis, "sunrise": daily[0]["sunrise"], "sunset": daily[0]["sunset"]}

    # arsip harian
    wp = D / "weather.csv"
    rows = {}
    if wp.exists():
        with wp.open(encoding="utf-8") as f:
            for r in csv.DictReader(f): rows[r["date"]] = r
    rows[daily[0]["date"]] = {"date": daily[0]["date"], "tmax": daily[0]["tmax"], "tmin": daily[0]["tmin"], "rain": daily[0]["rain"], "rh": cur["relative_humidity_2m"], "aqi": aqc.get("us_aqi") or "", "vis": vis}
    with wp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "tmax", "tmin", "rain", "rh", "aqi", "vis"]); w.writeheader()
        for d in sorted(rows): w.writerow(rows[d])

    # normal iklim (cache sekali)
    np_ = D / "climate_normals.json"
    normals = load(np_, {})
    if not normals:
        md = now.strftime("%m-%d"); vals = []
        for y in range(now.year - 10, now.year):
            try:
                a = get(f"https://archive-api.open-meteo.com/v1/archive?latitude={LAT}&longitude={LON}&start_date={y}-{md}&end_date={y}-{md}&daily=temperature_2m_mean&timezone={TZ}")
                v = a["daily"]["temperature_2m_mean"][0]
                if v is not None: vals.append(v)
            except Exception: pass
        normals[md] = round(statistics.mean(vals), 2) if vals else None
        np_.write_text(json.dumps(normals, indent=2), encoding="utf-8")
    today_mean = (daily[0]["tmax"] + daily[0]["tmin"]) / 2
    normal = normals.get(now.strftime("%m-%d"))
    anomaly = round(today_mean - normal, 2) if normal is not None else None

    # korelasi cuaca x uptime
    up = {}
    up_p = D / "uptime.csv"
    if up_p.exists():
        with up_p.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                a = up.setdefault(r["date_utc"], [0, 0]); a[1] += 1; a[0] += int(r.get("online", 0) or 0)
    pairs = [(float(rows[d]["rain"] or 0), 1 - up[d][0] / up[d][1]) for d in rows if d in up and up[d][1]]
    rainy = [o for r, o in pairs if r >= 1]; dry = [o for r, o in pairs if r < 1]
    corr = None
    if len(pairs) > 3:
        xs = [p[0] for p in pairs]; ys = [p[1] for p in pairs]
        mx, my = statistics.mean(xs), statistics.mean(ys)
        num = sum((x - mx) * (y - my) for x, y in pairs)
        den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
        corr = round(num / den, 3) if den else None
    corr_txt = f"Offline saat hujan {round(100*statistics.mean(rainy),1)}% vs cerah {round(100*statistics.mean(dry),1)}%" if rainy and dry else "Data belum cukup"

    # monsoon
    last30 = [float(rows[d]["rain"] or 0) for d in sorted(rows)[-30:]]
    cum30 = round(sum(last30), 1)
    season = "hujan" if cum30 >= 150 else ("peralihan" if cum30 >= 60 else "kemarau")
    monsoon = {"cum30": cum30, "season": season, "index": min(100, round(cum30 / 3))}

    # rain-gauge kamera
    env = load(D / "env.json", {})
    gauge = {}
    for k, v in env.items():
        gauge[k] = round(v.get("rain", 0) * 10, 1)
    raingauge = {"per_key": gauge, "city_mm_est": round(statistics.mean(gauge.values()), 1) if gauge else 0, "api_mm": cur["precipitation"]}

    # flood risk
    rain24 = round(sum(h["precip"] for h in hourly), 1)
    river = max([v.get("flood", 0) for k, v in env.items() if any(w in k for w in RIVER)] or [0])
    risk = min(100, round(rain24 * 2 + river * 60))
    level = "awas" if risk >= 70 else ("siaga" if risk >= 45 else ("waspada" if risk >= 25 else "normal"))
    per_key = {k: min(100, round(v.get("flood", 0) * 70 + rain24 * 1.5)) for k, v in env.items()}
    flood = {"risk": risk, "level": level, "rain24": rain24, "river_score": river, "per_key": per_key}

    # haze
    haze_index = min(100, round((aqc.get("pm2_5") or 0) * 1.2 + (aqc.get("dust") or 0) * 0.5 + (aqc.get("us_aqi") or 0) / 2 + max(0, (10000 - vis) / 10000) * 30))
    haze = {"index": haze_index, "level": "berbahaya" if haze_index >= 80 else ("tidak sehat" if haze_index >= 60 else ("sedang" if haze_index >= 35 else "baik")), "pm25": aqc.get("pm2_5"), "dust": aqc.get("dust"), "aqi": aqc.get("us_aqi"), "visibility": vis}

    # health
    hi = round(heat_index_c(cur["temperature_2m"], cur["relative_humidity_2m"]), 1)
    hcat = "bahaya" if hi >= 41 else ("ekstrem" if hi >= 35 else ("waspada" if hi >= 30 else "aman"))
    aqcat = "baik" if (aqc.get("us_aqi") or 0) <= 50 else ("sedang" if (aqc.get("us_aqi") or 0) <= 100 else ("tidak sehat" if (aqc.get("us_aqi") or 0) <= 150 else "berbahaya"))
    advice = ("Hindari aktivitas luar ruangan; minum banyak air." if hcat in ("bahaya", "ekstrem") else ("Batasi aktivitas berat di luar; pakai masker bila AQI tidak sehat." if hcat == "waspada" or aqcat in ("tidak sehat", "berbahaya") else ("Aman beraktivitas di luar." if aqcat == "baik" else ("Kurangi aktivitas luar bila sensitif.")))
    health = {"heat_index": hi, "category": hcat, "aqi_category": aqcat, "advice": advice}

    # golden hour
    sr = daily[0]["sunrise"]; ss = daily[0]["sunset"]
    cloud = cur["cloud_cover"]
    golden = {"sunrise": sr, "sunset": ss, "golden_am": sr + " – +60m", "golden_pm": ss + " -60m – " + ss, "cloud": cloud, "score": max(0, 100 - cloud), "best_time": ss if cloud < 60 else sr}

    # alerts (CAP-ready)
    alerts = []
    def add(event, sev, urg, cert, headline, desc, instr):
        alerts.append({"id": event.lower().replace(" ", "-") + "-" + now.strftime("%Y%m%d"), "event": event, "severity": sev, "urgency": urg, "certainty": cert, "headline": headline, "description": desc, "instruction": instr, "onset": now.strftime("%Y-%m-%dT%H:%M:%S+07:00"), "expires": (now + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%S+07:00"), "area": "Kota Palembang & sekitarnya", "polygon": "-2.85,104.60 -2.85,104.90 -3.15,104.90 -3.15,104.60 -2.85,104.60"})
    if risk >= 45: add("Banjir", "Severe" if risk >= 70 else "Moderate", "Expected", "Likely", f"Risiko banjir {level} (indeks {risk})", f"Hujan 24 jam {rain24} mm; skor sungai {river}.", "Pantau kamera sungai; hindari area rendah; siapkan evakuasi.")
    if cur["weather_code"] in (95, 96, 99): add("Badai Petir", "Severe", "Immediate", "Observed", "Badai petir teramati", "Kode cuaca badai petir aktif.", "Hindari ruang terbuka & pohon; cabut elektronik sensitif.")
    if haze_index >= 60: add("Kabut Asap", "Moderate" if haze_index < 80 else "Severe", "Expected", "Likely", f"Kabut asap {haze['level']} (indeks {haze_index})", f"PM2.5 {aqc.get('pm2_5')} µg/m³; jarak pandang {vis} m.", "Pakai masker N95; batasi aktivitas luar; tutup jendela.")
    if hi >= 35: add("Panas Ekstrem", "Moderate" if hi < 41 else "Severe", "Expected", "Likely", f"Heat index {hi}°C ({hcat})", f"Suhu {cur['temperature_2m']}°C RH {cur['relative_humidity_2m']}%.", "Minum air berkala; hindari matahari siang; cek lansia/anak.")
    if cur["wind_gusts_10m"] >= 60: add("Angin Kencang", "Moderate", "Expected", "Likely", f"Hembusan angin {cur['wind_gusts_10m']} km/j", "Angin kencang berpotensi robohkan pohon/baliho.", "Jauhi pohon, baliho, & struktur sementara.")
    (D / "alerts.json").write_text(json.dumps(alerts, indent=2, ensure_ascii=False), encoding="utf-8")

    # trigger postcard
    lastp = load(D / "last_precip.json", {"p": 0})
    trigger = None
    if cur["weather_code"] in (95, 96, 99): trigger = "badai"
    elif cur["precipitation"] > 0 and lastp.get("p", 0) == 0: trigger = "hujan-mulai"
    elif haze_index >= 60: trigger = "kabut"
    (D / "last_precip.json").write_text(json.dumps({"p": cur["precipitation"]}), encoding="utf-8")

    weather = {"generated_at": now.isoformat(), "current": current, "hourly": hourly, "daily": daily, "flood": flood, "haze": haze, "health": health, "golden": golden, "monsoon": monsoon, "climate": {"today_mean": round(today_mean, 1), "normal": normal, "anomaly": anomaly}, "raingauge": raingauge, "correlation": {"corr": corr, "text": corr_txt}, "alerts": alerts, "postcard_trigger": trigger}
    (D / "weather.json").write_text(json.dumps(weather, indent=2, ensure_ascii=False), encoding="utf-8")

    L = ["# 🌦️ Weather Intelligence — " + now.strftime("%d %b %Y %H:%M WIB"), "",
         f"## Saat ini: {current['desc']}, {current['temp']}°C (terasa {current['feels']}°C), RH {current['rh']}%, angin {current['wind']} km/j, AQI {current['aqi']}", "",
         f"## Flood risk: {risk}/100 ({level}) · hujan 24h {rain24} mm", f"## Haze: {haze_index}/100 ({haze['level']})", f"## Health: heat index {hi}°C ({hcat}) · AQI {aqcat} · {advice}", f"## Golden hour: {golden['best_time']} (skor {golden['score']})", f"## Monsoon: {season} · kumulatif 30h {cum30} mm (indeks {monsoon['index']})", f"## Anomali iklim: {anomaly}°C vs normal", f"## Korelasi hujan×offline: r={corr} · {corr_txt}", f"## Rain-gauge kamera: {raingauge['city_mm_est']} mm (API {raingauge['api_mm']} mm)", "",
         "## Alert aktif (CAP):"] + ([f"- **{a['event']}** ({a['severity']}): {a['headline']}" for a in alerts] or ["- tidak ada"])
    Path("WEATHER.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("[✓] weather intelligence + CAP alerts")

if __name__ == "__main__":
    main()
