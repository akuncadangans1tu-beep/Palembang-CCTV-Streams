#!/usr/bin/env python3
"""Cuaca lengkap: arsip, korelasi uptime, monsoon, anomali iklim, rain-gauge kamera, flood risk,
haze, health, golden hour, alert CAP, trigger postcard.
Output: data/weather.json, data/weather.csv, data/alerts.json, data/climate_normals.json,
data/last_precip.json, WEATHER.md."""
import json, csv, math, urllib.request, statistics
from pathlib import Path
from datetime import datetime, timezone, timedelta

D = Path("data"); D.mkdir(exist_ok=True)
LAT, LON = -2.99, 104.75
TZ = "Asia%2FJakarta"
WMO = {0: "Cerah", 1: "Cerah berawan", 2: "Berawan", 3: "Mendung", 45: "Kabut", 48: "Kabut beku",
       51: "Gerimis", 53: "Gerimis", 55: "Gerimis lebat", 61: "Hujan", 63: "Hujan", 65: "Hujan lebat",
       71: "Salju", 80: "Hujan lokal", 81: "Hujan lokal", 82: "Hujan lebat",
       95: "Badai petir", 96: "Badai petir", 99: "Badai petir"}
RIVER = ("musi", "sekanak", "bendung", "kali", "sungai", "banjir", "air")


def get(u):
    req = urllib.request.Request(u, headers={"User-Agent": "palembang-cctv-weather/1.0"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def load(p, d):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return d


def heat_index_c(t, rh):
    tf = t * 9 / 5 + 32
    if tf < 80:
        return t
    hi = (-42.379 + 2.04901523 * tf + 10.14333127 * rh - 0.22475541 * tf * rh
          - 0.00683783 * tf * tf - 0.05481717 * rh * rh + 0.00122874 * tf * tf * rh
          + 0.00085282 * tf * rh * rh - 0.00000199 * tf * tf * rh * rh)
    return (hi - 32) * 5 / 9


def level_flood(risk):
    if risk >= 70:
        return "awas"
    if risk >= 45:
        return "siaga"
    if risk >= 25:
        return "waspada"
    return "normal"


def level_haze(v):
    if v >= 80:
        return "berbahaya"
    if v >= 60:
        return "tidak sehat"
    if v >= 35:
        return "sedang"
    return "baik"


def level_heat(v):
    if v >= 41:
        return "bahaya"
    if v >= 35:
        return "ekstrem"
    if v >= 30:
        return "waspada"
    return "aman"


def level_aqi(v):
    if v <= 50:
        return "baik"
    if v <= 100:
        return "sedang"
    if v <= 150:
        return "tidak sehat"
    return "berbahaya"


def main():
    now = datetime.now(timezone(timedelta(hours=7)))
    fc = get("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
             "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,cloud_cover,pressure_msl,wind_speed_10m,wind_gusts_10m,is_day"
             "&hourly=temperature_2m,precipitation_probability,precipitation,weather_code,visibility"
             "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,weather_code,sunrise,sunset,uv_index_max"
             "&timezone=%s&forecast_days=7" % (LAT, LON, TZ))
    aq = get("https://air-quality-api.open-meteo.com/v1/air-quality?latitude=%s&longitude=%s"
             "&current=us_aqi,pm2_5,pm10,dust,uv_index&timezone=%s" % (LAT, LON, TZ))
    cur, hr, dl, aqc = fc["current"], fc["hourly"], fc["daily"], aq["current"]

    hourly = []
    for i in range(min(24, len(hr["time"]))):
        hourly.append({"t": hr["time"][i], "temp": hr["temperature_2m"][i],
                       "prob": hr["precipitation_probability"][i], "precip": hr["precipitation"][i],
                       "code": hr["weather_code"][i], "vis": hr["visibility"][i]})
    daily = []
    for i in range(len(dl["time"])):
        daily.append({"date": dl["time"][i], "tmax": dl["temperature_2m_max"][i], "tmin": dl["temperature_2m_min"][i],
                      "rain": dl["precipitation_sum"][i], "prob": dl["precipitation_probability_max"][i],
                      "code": dl["weather_code"][i], "sunrise": dl["sunrise"][i], "sunset": dl["sunset"][i],
                      "uv": dl["uv_index_max"][i]})
    vis = (hourly[0]["vis"] if hourly else None) or 10000
    current = {"temp": cur["temperature_2m"], "feels": cur["apparent_temperature"], "rh": cur["relative_humidity_2m"],
               "wind": cur["wind_speed_10m"], "gust": cur["wind_gusts_10m"], "precip": cur["precipitation"],
               "code": cur["weather_code"], "desc": WMO.get(cur["weather_code"], "-"), "cloud": cur["cloud_cover"],
               "pressure": cur["pressure_msl"], "is_day": cur["is_day"], "uv": aqc.get("uv_index"),
               "aqi": aqc.get("us_aqi"), "pm25": aqc.get("pm2_5"), "pm10": aqc.get("pm10"),
               "dust": aqc.get("dust"), "visibility": vis,
               "sunrise": daily[0]["sunrise"], "sunset": daily[0]["sunset"]}

    # ---- arsip harian ----
    wp = D / "weather.csv"
    rows = {}
    if wp.exists():
        with wp.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                rows[r["date"]] = r
    rows[daily[0]["date"]] = {"date": daily[0]["date"], "tmax": daily[0]["tmax"], "tmin": daily[0]["tmin"],
                              "rain": daily[0]["rain"], "rh": cur["relative_humidity_2m"],
                              "aqi": aqc.get("us_aqi") or "", "vis": vis}
    with wp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "tmax", "tmin", "rain", "rh", "aqi", "vis"])
        w.writeheader()
        for d in sorted(rows):
            w.writerow(rows[d])

    # ---- normal iklim (cache sekali) ----
    np_ = D / "climate_normals.json"
    normals = load(np_, {})
    md = now.strftime("%m-%d")
    if md not in normals:
        vals = []
        for y in range(now.year - 10, now.year):
            try:
                a = get("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s"
                        "&start_date=%s-%s&end_date=%s-%s&daily=temperature_2m_mean&timezone=%s" % (LAT, LON, y, md, y, md, TZ))
                v = a["daily"]["temperature_2m_mean"][0]
                if v is not None:
                    vals.append(v)
            except Exception:
                pass
        normals[md] = round(statistics.mean(vals), 2) if vals else None
        np_.write_text(json.dumps(normals, indent=2), encoding="utf-8")
    today_mean = (daily[0]["tmax"] + daily[0]["tmin"]) / 2
    normal = normals.get(md)
    anomaly = round(today_mean - normal, 2) if normal is not None else None

    # ---- korelasi cuaca x uptime ----
    up = {}
    up_p = D / "uptime.csv"
    if up_p.exists():
        with up_p.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                a = up.setdefault(r["date_utc"], [0, 0])
                a[1] += 1
                a[0] += int(r.get("online", 0) or 0)
    pairs = []
    for d in rows:
        if d in up and up[d][1]:
            pairs.append((float(rows[d]["rain"] or 0), 1 - up[d][0] / up[d][1]))
    rainy = [o for r, o in pairs if r >= 1]
    dry = [o for r, o in pairs if r < 1]
    corr = None
    if len(pairs) > 3:
        xs = [p[0] for p in pairs]; ys = [p[1] for p in pairs]
        mx, my = statistics.mean(xs), statistics.mean(ys)
        num = sum((x - mx) * (y - my) for x, y in pairs)
        den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
        corr = round(num / den, 3) if den else None
    if rainy and dry:
        corr_txt = "Offline saat hujan %.1f%% vs cerah %.1f%%" % (100 * statistics.mean(rainy), 100 * statistics.mean(dry))
    else:
        corr_txt = "Data belum cukup"

    # ---- monsoon ----
    last30 = [float(rows[d]["rain"] or 0) for d in sorted(rows)[-30:]]
    cum30 = round(sum(last30), 1)
    if cum30 >= 150:
        season = "hujan"
    elif cum30 >= 60:
        season = "peralihan"
    else:
        season = "kemarau"
    monsoon = {"cum30": cum30, "season": season, "index": min(100, round(cum30 / 3))}

    # ---- rain-gauge kamera (dari env.json) ----
    env = load(D / "env.json", {})
    status = load("status.json", {"streams": []})
    names = {s["key"]: (s.get("name", "") + " " + s.get("group", "")).lower() for s in status["streams"]}
    gauge = {k: round(v.get("rain", 0) * 10, 1) for k, v in env.items()}
    raingauge = {"per_key": gauge,
                 "city_mm_est": round(statistics.mean(gauge.values()), 1) if gauge else 0,
                 "api_mm": cur["precipitation"]}

    # ---- flood risk ----
    rain24 = round(sum(h["precip"] for h in hourly), 1)
    river_scores = [v.get("flood", 0) for k, v in env.items() if any(w in names.get(k, "") for w in RIVER)]
    river = max(river_scores) if river_scores else 0
    risk = min(100, round(rain24 * 2 + river * 60))
    flood = {"risk": risk, "level": level_flood(risk), "rain24": rain24, "river_score": river,
             "per_key": {k: min(100, round(v.get("flood", 0) * 70 + rain24 * 1.5)) for k, v in env.items()}}

    # ---- haze ----
    pm25 = aqc.get("pm2_5") or 0
    dust = aqc.get("dust") or 0
    aqi = aqc.get("us_aqi") or 0
    haze_index = min(100, round(pm25 * 1.2 + dust * 0.5 + aqi / 2 + max(0, (10000 - vis) / 10000) * 30))
    haze = {"index": haze_index, "level": level_haze(haze_index), "pm25": pm25, "dust": dust, "aqi": aqi, "visibility": vis}

    # ---- health ----
    hi = round(heat_index_c(cur["temperature_2m"], cur["relative_humidity_2m"]), 1)
    hcat = level_heat(hi)
    aqcat = level_aqi(aqi)
    if hcat in ("bahaya", "ekstrem"):
        advice = "Hindari aktivitas luar ruangan; minum banyak air."
    elif hcat == "waspada" or aqcat in ("tidak sehat", "berbahaya"):
        advice = "Batasi aktivitas berat di luar; pakai masker bila AQI tidak sehat."
    elif aqcat == "baik":
        advice = "Aman beraktivitas di luar."
    else:
        advice = "Kurangi aktivitas luar bila sensitif."
    health = {"heat_index": hi, "category": hcat, "aqi_category": aqcat, "advice": advice}

    # ---- golden hour ----
    sr, ss = daily[0]["sunrise"], daily[0]["sunset"]
    cloud = cur["cloud_cover"]
    golden = {"sunrise": sr, "sunset": ss, "golden_am": sr + " - +60m", "golden_pm": ss + " -60m - " + ss,
              "cloud": cloud, "score": max(0, 100 - cloud), "best_time": ss if cloud < 60 else sr}

    # ---- alerts (CAP-ready) ----
    alerts = []

    def add(event, sev, urg, cert, headline, desc, instr):
        alerts.append({"id": event.lower().replace(" ", "-") + "-" + now.strftime("%Y%m%d"),
                       "event": event, "severity": sev, "urgency": urg, "certainty": cert,
                       "headline": headline, "description": desc, "instruction": instr,
                       "onset": now.strftime("%Y-%m-%dT%H:%M:%S+07:00"),
                       "expires": (now + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%S+07:00"),
                       "area": "Kota Palembang & sekitarnya",
                       "polygon": "-2.85,104.60 -2.85,104.90 -3.15,104.90 -3.15,104.60 -2.85,104.60"})

    if risk >= 45:
        add("Banjir", "Severe" if risk >= 70 else "Moderate", "Expected", "Likely",
            "Risiko banjir %s (indeks %s)" % (flood["level"], risk),
            "Hujan 24 jam %s mm; skor sungai %s." % (rain24, river),
            "Pantau kamera sungai; hindari area rendah; siapkan evakuasi.")
    if cur["weather_code"] in (95, 96, 99):
        add("Badai Petir", "Severe", "Immediate", "Observed", "Badai petir teramati",
            "Kode cuaca badai petir aktif.", "Hindari ruang terbuka & pohon; cabut elektronik sensitif.")
    if haze_index >= 60:
        add("Kabut Asap", "Moderate" if haze_index < 80 else "Severe", "Expected", "Likely",
            "Kabut asap %s (indeks %s)" % (haze["level"], haze_index),
            "PM2.5 %s ug/m3; jarak pandang %s m." % (pm25, vis),
            "Pakai masker N95; batasi aktivitas luar; tutup jendela.")
    if hi >= 35:
        add("Panas Ekstrem", "Moderate" if hi < 41 else "Severe", "Expected", "Likely",
            "Heat index %s C (%s)" % (hi, hcat),
            "Suhu %s C RH %s%%." % (cur["temperature_2m"], cur["relative_humidity_2m"]),
            "Minum air berkala; hindari matahari siang; cek lansia/anak.")
    if cur["wind_gusts_10m"] >= 60:
        add("Angin Kencang", "Moderate", "Expected", "Likely",
            "Hembusan angin %s km/j" % cur["wind_gusts_10m"],
            "Angin kencang berpotensi robohkan pohon/baliho.", "Jauhi pohon, baliho, & struktur sementara.")
    (D / "alerts.json").write_text(json.dumps(alerts, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- trigger postcard ----
    lastp = load(D / "last_precip.json", {"p": 0})
    trigger = None
    if cur["weather_code"] in (95, 96, 99):
        trigger = "badai"
    elif cur["precipitation"] > 0 and lastp.get("p", 0) == 0:
        trigger = "hujan-mulai"
    elif haze_index >= 60:
        trigger = "kabut"
    (D / "last_precip.json").write_text(json.dumps({"p": cur["precipitation"]}), encoding="utf-8")

    weather = {"generated_at": now.isoformat(), "current": current, "hourly": hourly, "daily": daily,
               "flood": flood, "haze": haze, "health": health, "golden": golden, "monsoon": monsoon,
               "climate": {"today_mean": round(today_mean, 1), "normal": normal, "anomaly": anomaly},
               "raingauge": raingauge, "correlation": {"corr": corr, "text": corr_txt},
               "alerts": alerts, "postcard_trigger": trigger}
    (D / "weather.json").write_text(json.dumps(weather, indent=2, ensure_ascii=False), encoding="utf-8")

    L = ["# Weather Intelligence - " + now.strftime("%d %b %Y %H:%M WIB"), "",
         "## Saat ini: %s, %s C (terasa %s C), RH %s%%, angin %s km/j, AQI %s" % (current["desc"], current["temp"], current["feels"], current["rh"], current["wind"], current["aqi"]), "",
         "## Flood risk: %s/100 (%s) - hujan 24h %s mm" % (risk, flood["level"], rain24),
         "## Haze: %s/100 (%s)" % (haze_index, haze["level"]),
         "## Health: heat index %s C (%s) - AQI %s - %s" % (hi, hcat, aqcat, advice),
         "## Golden hour: %s (skor %s)" % (golden["best_time"], golden["score"]),
         "## Monsoon: %s - kumulatif 30h %s mm (indeks %s)" % (season, cum30, monsoon["index"]),
         "## Anomali iklim: %s C vs normal" % anomaly,
         "## Korelasi hujan x offline: r=%s - %s" % (corr, corr_txt),
         "## Rain-gauge kamera: %s mm (API %s mm)" % (raingauge["city_mm_est"], raingauge["api_mm"]), "",
         "## Alert aktif (CAP):"]
    L += ["- **%s** (%s): %s" % (a["event"], a["severity"], a["headline"]) for a in alerts] or ["- tidak ada"]
    Path("WEATHER.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("[ok] weather intelligence + CAP alerts")


if __name__ == "__main__":
    main()
