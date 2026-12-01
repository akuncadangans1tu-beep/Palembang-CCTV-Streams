#!/usr/bin/env python3
"""Cuaca lengkap (hardened, tidak crash bila API gagal): arsip, korelasi uptime, monsoon,
anomali iklim, rain-gauge kamera, flood risk, haze, health, golden hour, alert CAP, trigger postcard.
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


def get(u, default=None):
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "palembang-cctv-weather/1.0"})
        return json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:
        print("[warn] fetch gagal:", u[:80], e)
        return default


def load(p, d):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return d


def g(d, k, default=0):
    v = (d or {}).get(k)
    return default if v is None else v


def heat_index_c(t, rh):
    tf = t * 9 / 5 + 32
    if tf < 80:
        return t
    hi = (-42.379 + 2.04901523 * tf + 10.14333127 * rh - 0.22475541 * tf * rh
          - 0.00683783 * tf * tf - 0.05481717 * rh * rh + 0.00122874 * tf * tf * rh
          + 0.00085282 * tf * rh * rh - 0.00000199 * tf * tf * rh * rh)
    return (hi - 32) * 5 / 9


def level_flood(v):
    return "awas" if v >= 70 else "siaga" if v >= 45 else "waspada" if v >= 25 else "normal"


def level_haze(v):
    return "berbahaya" if v >= 80 else "tidak sehat" if v >= 60 else "sedang" if v >= 35 else "baik"


def level_heat(v):
    return "bahaya" if v >= 41 else "ekstrem" if v >= 35 else "waspada" if v >= 30 else "aman"


def level_aqi(v):
    return "baik" if v <= 50 else "sedang" if v <= 100 else "tidak sehat" if v <= 150 else "berbahaya"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def main():
    now = datetime.now(timezone(timedelta(hours=7)))
    fc = get("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
             "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,cloud_cover,pressure_msl,wind_speed_10m,wind_gusts_10m,is_day"
             "&hourly=temperature_2m,precipitation_probability,precipitation,weather_code,visibility"
             "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,weather_code,sunrise,sunset,uv_index_max"
             "&timezone=%s&forecast_days=7" % (LAT, LON, TZ), {}) or {}
    aq = get("https://air-quality-api.open-meteo.com/v1/air-quality?latitude=%s&longitude=%s"
             "&current=us_aqi,pm2_5,pm10,dust,uv_index&timezone=%s" % (LAT, LON, TZ), {}) or {}
    cur = fc.get("current") or {}
    hr = fc.get("hourly") or {}
    dl = fc.get("daily") or {}
    aqc = aq.get("current") or {}

    htimes = hr.get("time") or []
    hourly = []
    for i in range(min(24, len(htimes))):
        hourly.append({"t": htimes[i],
                       "temp": g(hr.get("temperature_2m"), i) if isinstance(hr.get("temperature_2m"), list) else 0,
                       "prob": (hr.get("precipitation_probability") or [0] * len(htimes))[i],
                       "precip": (hr.get("precipitation") or [0] * len(htimes))[i],
                       "code": (hr.get("weather_code") or [0] * len(htimes))[i],
                       "vis": (hr.get("visibility") or [10000] * len(htimes))[i]})
    dtimes = dl.get("time") or []
    daily = []
    for i in range(len(dtimes)):
        daily.append({"date": dtimes[i],
                      "tmax": (dl.get("temperature_2m_max") or [0] * len(dtimes))[i],
                      "tmin": (dl.get("temperature_2m_min") or [0] * len(dtimes))[i],
                      "rain": (dl.get("precipitation_sum") or [0] * len(dtimes))[i],
                      "prob": (dl.get("precipitation_probability_max") or [0] * len(dtimes))[i],
                      "code": (dl.get("weather_code") or [0] * len(dtimes))[i],
                      "sunrise": (dl.get("sunrise") or [""] * len(dtimes))[i],
                      "sunset": (dl.get("sunset") or [""] * len(dtimes))[i],
                      "uv": (dl.get("uv_index_max") or [0] * len(dtimes))[i]})
    vis = (hourly[0]["vis"] if hourly else None) or 10000
    current = {"temp": g(cur, "temperature_2m"), "feels": g(cur, "apparent_temperature"),
               "rh": g(cur, "relative_humidity_2m"), "wind": g(cur, "wind_speed_10m"),
               "gust": g(cur, "wind_gusts_10m"), "precip": g(cur, "precipitation"),
               "code": g(cur, "weather_code"), "desc": WMO.get(g(cur, "weather_code"), "-"),
               "cloud": g(cur, "cloud_cover"), "pressure": g(cur, "pressure_msl"),
               "is_day": g(cur, "is_day", 1), "uv": aqc.get("uv_index"), "aqi": aqc.get("us_aqi"),
               "pm25": aqc.get("pm2_5"), "pm10": aqc.get("pm10"), "dust": aqc.get("dust"),
               "visibility": vis,
               "sunrise": daily[0]["sunrise"] if daily else "", "sunset": daily[0]["sunset"] if daily else ""}

    # ---- arsip harian ----
    wp = D / "weather.csv"
    rows = {}
    if wp.exists():
        try:
            with wp.open(encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if r.get("date"):
                        rows[r["date"]] = r
        except Exception as e:
            print("[warn] baca weather.csv:", e)
    if daily:
        rows[daily[0]["date"]] = {"date": daily[0]["date"], "tmax": daily[0]["tmax"], "tmin": daily[0]["tmin"],
                                  "rain": daily[0]["rain"], "rh": current["rh"],
                                  "aqi": aqc.get("us_aqi") or "", "vis": vis}
    try:
        with wp.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["date", "tmax", "tmin", "rain", "rh", "aqi", "vis"])
            w.writeheader()
            for d in sorted(rows):
                w.writerow(rows[d])
    except Exception as e:
        print("[warn] tulis weather.csv:", e)

    # ---- normal iklim (cache sekali) ----
    normals = load(D / "climate_normals.json", {})
    md = now.strftime("%m-%d")
    if md not in normals:
        vals = []
        for y in range(now.year - 10, now.year):
            a = get("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s"
                    "&start_date=%s-%s&end_date=%s-%s&daily=temperature_2m_mean&timezone=%s" % (LAT, LON, y, md, y, md, TZ))
            if a:
                v = ((a.get("daily") or {}).get("temperature_2m_mean") or [None])[0]
                if v is not None:
                    vals.append(v)
        normals[md] = round(statistics.mean(vals), 2) if vals else None
        try:
            (D / "climate_normals.json").write_text(json.dumps(normals, indent=2), encoding="utf-8")
        except Exception as e:
            print("[warn] tulis normals:", e)
    today_mean = ((daily[0]["tmax"] + daily[0]["tmin"]) / 2) if daily else None
    normal = normals.get(md)
    anomaly = round(today_mean - normal, 2) if (today_mean is not None and normal is not None) else None

    # ---- korelasi cuaca x uptime ----
    up = {}
    up_p = D / "uptime.csv"
    if up_p.exists():
        try:
            with up_p.open(encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    a = up.setdefault(r.get("date_utc", ""), [0, 0])
                    a[1] += 1
                    a[0] += int(r.get("online", 0) or 0)
        except Exception as e:
            print("[warn] baca uptime.csv:", e)
    pairs = []
    for d in rows:
        if d in up and up[d][1]:
            try:
                pairs.append((float(rows[d].get("rain") or 0), 1 - up[d][0] / up[d][1]))
            except Exception:
                pass
    rainy = [o for r, o in pairs if r >= 1]
    dry = [o for r, o in pairs if r < 1]
    corr = None
    if len(pairs) > 3:
        xs = [p[0] for p in pairs]; ys = [p[1] for p in pairs]
        mx, my = statistics.mean(xs), statistics.mean(ys)
        num = sum((x - mx) * (y - my) for x, y in pairs)
        den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
        corr = round(num / den, 3) if den else None
    mr, mdry = mean(rainy), mean(dry)
    corr_txt = ("Offline saat hujan %.1f%% vs cerah %.1f%%" % (100 * mr, 100 * mdry)) if (mr is not None and mdry is not None) else "Data belum cukup"

    # ---- monsoon ----
    last30 = []
    for d in sorted(rows)[-30:]:
        try:
            last30.append(float(rows[d].get("rain") or 0))
        except Exception:
            pass
    cum30 = round(sum(last30), 1)
    season = "hujan" if cum30 >= 150 else "peralihan" if cum30 >= 60 else "kemarau"
    monsoon = {"cum30": cum30, "season": season, "index": min(100, round(cum30 / 3))}

    # ---- rain-gauge kamera ----
    env = load(D / "env.json", {})
    status = load("status.json", {"streams": []})
    names = {s.get("key"): (s.get("name", "") + " " + s.get("group", "")).lower() for s in status.get("streams", [])}
    gauge = {k: round(g(v, "rain") * 10, 1) for k, v in env.items()}
    mg = mean(list(gauge.values()))
    raingauge = {"per_key": gauge, "city_mm_est": round(mg, 1) if mg is not None else 0, "api_mm": current["precip"]}

    # ---- flood risk ----
    rain24 = round(sum(g(h, "precip") for h in hourly), 1)
    river_scores = [g(v, "flood") for k, v in env.items() if any(w in names.get(k, "") for w in RIVER)]
    river = max(river_scores) if river_scores else 0
    risk = min(100, round(rain24 * 2 + river * 60))
    flood = {"risk": risk, "level": level_flood(risk), "rain24": rain24, "river_score": river,
             "per_key": {k: min(100, round(g(v, "flood") * 70 + rain24 * 1.5)) for k, v in env.items()}}

    # ---- haze ----
    pm25 = g(aqc, "pm2_5"); dust = g(aqc, "dust"); aqi = g(aqc, "us_aqi")
    haze_index = min(100, round(pm25 * 1.2 + dust * 0.5 + aqi / 2 + max(0, (10000 - vis) / 10000) * 30))
    haze = {"index": haze_index, "level": level_haze(haze_index), "pm25": pm25, "dust": dust, "aqi": aqi, "visibility": vis}

    # ---- health ----
    hi = round(heat_index_c(current["temp"], current["rh"]), 1)
    hcat = level_heat(hi); aqcat = level_aqi(aqi)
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
    sr, ss = current["sunrise"], current["sunset"]
    cloud = current["cloud"]
    golden = {"sunrise": sr, "sunset": ss, "golden_am": (sr + " - +60m") if sr else "",
              "golden_pm": (ss + " -60m - " + ss) if ss else "",
              "cloud": cloud, "score": max(0, 100 - cloud), "best_time": (ss if cloud < 60 else sr) or ""}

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
    if current["code"] in (95, 96, 99):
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
            "Suhu %s C RH %s%%." % (current["temp"], current["rh"]),
            "Minum air berkala; hindari matahari siang; cek lansia/anak.")
    if current["gust"] >= 60:
        add("Angin Kencang", "Moderate", "Expected", "Likely",
            "Hembusan angin %s km/j" % current["gust"],
            "Angin kencang berpotensi robohkan pohon/baliho.", "Jauhi pohon, baliho, & struktur sementara.")
    try:
        (D / "alerts.json").write_text(json.dumps(alerts, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("[warn] tulis alerts:", e)

    # ---- trigger postcard ----
    lastp = load(D / "last_precip.json", {"p": 0})
    trigger = None
    if current["code"] in (95, 96, 99):
        trigger = "badai"
    elif current["precip"] > 0 and g(lastp, "p") == 0:
        trigger = "hujan-mulai"
    elif haze_index >= 60:
        trigger = "kabut"
    try:
        (D / "last_precip.json").write_text(json.dumps({"p": current["precip"]}), encoding="utf-8")
    except Exception as e:
        print("[warn] tulis last_precip:", e)

    weather = {"generated_at": now.isoformat(), "current": current, "hourly": hourly, "daily": daily,
               "flood": flood, "haze": haze, "health": health, "golden": golden, "monsoon": monsoon,
               "climate": {"today_mean": round(today_mean, 1) if today_mean is not None else None,
                           "normal": normal, "anomaly": anomaly},
               "raingauge": raingauge, "correlation": {"corr": corr, "text": corr_txt},
               "alerts": alerts, "postcard_trigger": trigger}
    try:
        (D / "weather.json").write_text(json.dumps(weather, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("[warn] tulis weather.json:", e)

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
    L += (["- **%s** (%s): %s" % (a["event"], a["severity"], a["headline"]) for a in alerts] or ["- tidak ada"])
    try:
        Path("WEATHER.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    except Exception as e:
        print("[warn] tulis WEATHER.md:", e)
    print("[ok] weather intelligence + CAP alerts")


if __name__ == "__main__":
    main()
