#!/usr/bin/env python3
"""Video peringatan dari CAP (resmi BMKG + komunitas). Output: assets/alert_video.mp4 + poster."""
import json, re, subprocess, urllib.request
from pathlib import Path
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont

A = Path("assets"); A.mkdir(exist_ok=True)
BMKG = "https://www.bmkg.go.id/alerts/nowcast/id"
W, H = 1280, 720
SEV = {"Severe": "#f87171", "Moderate": "#fbbf24", "Minor": "#60a5fa", "Info": "#22d3ee", "Unknown": "#22d3ee"}

def font(sz, bold=True):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else "")
    try: return ImageFont.truetype(p, sz)
    except Exception: return ImageFont.load_default()

def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for word in str(text).split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else: lines.append(cur); cur = word
    if cur: lines.append(cur)
    return lines

def slide(path, alert=None, intro=False, outro=False):
    im = Image.new("RGB", (W, H), "#081420"); d = ImageDraw.Draw(im)
    now = datetime.now(timezone(timedelta(hours=7))).strftime("%d %b %Y %H:%M WIB")
    if intro:
        d.rectangle([0, 0, W, 10], fill="#22d3ee")
        d.text((60, 250), "PERINGATAN DINI", fill="#eaf6ff", font=font(64))
        d.text((60, 340), "Palembang CCTV Streams — agregat CAP", fill="#9db8cc", font=font(28))
        d.text((60, 400), now, fill="#22d3ee", font=font(24))
    elif outro:
        d.rectangle([0, 0, W, 10], fill="#4ade80")
        d.text((60, 220), "Tetap waspada, tetap verifikasi.", fill="#eaf6ff", font=font(44))
        d.text((60, 300), "Alert komunitas = estimasi, BUKAN peringatan resmi.", fill="#fbbf24", font=font(26))
        d.text((60, 350), "Rujuk BMKG / BNPB untuk keputusan keselamatan.", fill="#9db8cc", font=font(26))
        d.text((60, 420), "github.com/akuncadangans1tu-beep/Palembang-CCTV-Streams", fill="#22d3ee", font=font(22))
    else:
        col = SEV.get(alert.get("severity", "Unknown"), "#22d3ee")
        d.rectangle([0, 0, W, 14], fill=col)
        d.rectangle([0, H - 60, W, H], fill="#0e2130")
        tag = "RESMI BMKG" if alert.get("official") else "KOMUNITAS (tidak resmi)"
        d.text((60, 50), tag, fill=col, font=font(26))
        d.text((60, 95), alert.get("event", "Peringatan"), fill="#eaf6ff", font=font(52))
        y = 180
        for ln in wrap(d, alert.get("headline", ""), font(30), W - 120)[:3]:
            d.text((60, y), ln, fill=col, font=font(30)); y += 40
        y += 10
        for ln in wrap(d, alert.get("description", ""), font(24, False), W - 120)[:4]:
            d.text((60, y), ln, fill="#cfe3f2", font=font(24, False)); y += 32
        y += 10
        for ln in wrap(d, "Instruksi: " + alert.get("instruction", ""), font(24, False), W - 120)[:3]:
            d.text((60, y), ln, fill="#fbbf24", font=font(24, False)); y += 32
        d.text((60, H - 45), "Area: %s  ·  %s  ·  %s" % (alert.get("area", "-"), alert.get("sender", "-"), now), fill="#9db8cc", font=font(20, False))
    im.save(path)
    return im

def get(u):
    try:
        return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "cap-video/1.0"}), timeout=30).read().decode("utf-8", "ignore")
    except Exception:
        return ""

def official_alerts():
    txt = get(BMKG); out = []
    for m in re.finditer(r"<entry[\s\S]*?</entry>", txt):
        b = m[0]
        t = re.sub(r"<[^>]+>", "", (re.search(r"<title[^>]*>([\s\S]*?)</title>", b) or [None, ""])[1]).strip()
        if not t: continue
        sev = "Severe" if re.search(r"awas", t, re.I) else "Moderate" if re.search(r"siaga|waspada", t, re.I) else "Info"
        out.append({"event": "Nowcast BMKG", "headline": t, "description": "Peringatan nowcast resmi BMKG.", "instruction": "Ikuti arahan BMKG/BNPB.", "area": "Indonesia", "sender": "bmkg.go.id", "severity": sev, "official": True})
    return out[:4]

def main():
    alerts = official_alerts()
    try:
        alerts += [dict(a, official=False) for a in json.loads(Path("data/alerts.json").read_text(encoding="utf-8"))][:4]
    except Exception:
        pass
    slides = [A / ("slide_%02d.png" % 0)]
    slide(slides[0], intro=True)
    for i, a in enumerate(alerts, 1):
        p = A / ("slide_%02d.png" % i); slide(p, alert=a); slides.append(p)
    p = A / ("slide_%02d.png" % (len(alerts) + 1)); slide(p, outro=True); slides.append(p)
    # poster
    Image.open(slides[1] if len(slides) > 2 else slides[0]).save(A / "alert_video_poster.jpg", quality=88)
    # concat list
    lst = A / "slides.txt"
    with lst.open("w") as f:
        for s in slides:
            f.write("file '%s'\nduration 6\n" % s.name)
        f.write("file '%s'\n" % slides[-1].name)
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-movflags", "+faststart", str(A / "alert_video_silent.mp4")]
    subprocess.run(cmd, check=True, capture_output=True)
    # narasi TTS (opsional)
    text = ". ".join([a.get("event", "") + ": " + a.get("headline", "") + ". " + a.get("instruction", "") for a in alerts]) or "Tidak ada peringatan aktif saat ini."
    wav = A / "narr.wav"
    have_tts = subprocess.run(["espeak-ng", "-v", "id", "-w", str(wav), text], capture_output=True).returncode == 0
    if have_tts:
        subprocess.run(["ffmpeg", "-y", "-i", str(A / "alert_video_silent.mp4"), "-i", str(wav), "-c:v", "copy", "-c:a", "aac", "-shortest", str(A / "alert_video.mp4")], check=True, capture_output=True)
    else:
        (A / "alert_video_silent.mp4").replace(A / "alert_video.mp4")
    for s in slides: s.unlink(missing_ok=True)
    lst.unlink(missing_ok=True); wav.unlink(missing_ok=True)
    (A / "alert_video_silent.mp4").unlink(missing_ok=True)
    print("[ok] alert_video.mp4 (%d slide, tts=%s)" % (len(slides), have_tts))

if __name__ == "__main__":
    main()
