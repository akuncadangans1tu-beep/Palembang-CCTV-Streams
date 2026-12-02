#!/usr/bin/env python3
"""Uji mingguan keamanan/validitas CAP: resmi BMKG (relay), komunitas, dan feed. Output CAP_TEST.md + data/cap_test.json."""
import json, re, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone, timedelta

D = Path("data"); D.mkdir(exist_ok=True)
WORKER = "https://palembang-cctv-weather.akuncadangans1tu.workers.dev"
BMKG = ["https://www.bmkg.go.id/alerts/nowcast/id", "https://www.bmkg.go.id/alerts/nowcast/en"]
CAP = "{urn:oasis:names:tc:emergency:cap:1.2}"
ENUM = {"status": {"Actual", "Exercise", "System", "Test", "Draft"},
        "msgType": {"Alert", "Update", "Cancel", "Ack", "Error"},
        "scope": {"Public", "Restricted", "Private"},
        "urgency": {"Immediate", "Expected", "Future", "Past", "Unknown"},
        "severity": {"Extreme", "Severe", "Moderate", "Minor", "Unknown"},
        "certainty": {"Observed", "Likely", "Possible", "Unlikely", "Unknown"}}
checks = []

def ck(name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": detail})

def fetch(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "cap-test/1.0"}), timeout=30)
    return r, r.read()

def safe_xml(raw):
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw: return False, "DOCTYPE/ENTITY (XXE risk)"
    if len(raw) > 5_000_000: return False, "payload >5MB"
    try: ET.fromstring(raw)
    except Exception as e: return False, "XML tidak well-formed: %s" % e
    return True, ""

def bad_links(raw):
    return re.findall(rb'(?:href|src)="(javascript:|data:|vbscript:)[^"]*"', raw, re.I)

def validate_cap(root, label, official):
    for info in root.iter(CAP + "info"):
        for field in ("urgency", "severity", "certainty"):
            el = info.find(CAP + field)
            ck("%s enum %s" % (label, field), el is not None and el.text in ENUM[field], (el.text if el is not None else "missing"))
        for field in ("category", "event"):
            ck("%s ada %s" % (label, field), info.find(CAP + field) is not None)
    sent = root.find(CAP + "sent"); exp = None
    for info in root.iter(CAP + "info"):
        e = info.find(CAP + "expires")
        if e is not None: exp = e
    try:
        s = datetime.fromisoformat(sent.text)
        ck("%s sent parse" % label, True)
        if exp is not None:
            e = datetime.fromisoformat(exp.text)
            ck("%s expires>sent" % label, e > s)
    except Exception as ex:
        ck("%s tanggal" % label, False, str(ex))
    for poly in root.iter(CAP + "polygon"):
        try:
            pairs = [p.split(",") for p in poly.text.split()]
            ok = all(-90 <= float(a) <= 90 and -180 <= float(b) <= 180 for a, b in pairs)
            ck("%s polygon valid" % label, ok)
        except Exception as ex:
            ck("%s polygon" % label, False, str(ex))
    sender = root.find(CAP + "sender")
    if official:
        ck("%s sender tepercaya" % label, sender is not None and "bmkg" in (sender.text or "").lower(), sender.text if sender is not None else "")
    else:
        head = root.find(CAP + "info/" + CAP + "headline")
        ck("%s label komunitas" % label, head is not None and "[Komunitas]" in (head.text or ""))

def main():
    # resmi BMKG langsung
    for u in BMKG:
        try:
            r, raw = fetch(u)
            ck("BMKG %s HTTP200" % u[-2:], r.status == 200)
            ok, why = safe_xml(raw); ck("BMKG %s aman/well-formed" % u[-2:], ok, why)
            ck("BMKG %s tanpa link jahat" % u[-2:], not bad_links(raw))
        except Exception as e:
            ck("BMKG %s fetch" % u[-2:], False, str(e))
    # relay worker
    try:
        r, raw = fetch(WORKER + "/cap/official.xml")
        ck("relay HTTP200", r.status == 200)
        ck("relay atribusi", "bmkg" in (r.headers.get("X-Relayed-From") or "").lower(), r.headers.get("X-Relayed-From"))
        ok, why = safe_xml(raw); ck("relay aman/well-formed", ok, why)
    except Exception as e:
        ck("relay fetch", False, str(e))
    # komunitas
    try:
        r, raw = fetch(WORKER + "/cap.xml")
        ok, why = safe_xml(raw); ck("komunitas aman/well-formed", ok, why)
        ck("komunitas tanpa link jahat", not bad_links(raw))
        if ok: validate_cap(ET.fromstring(raw), "komunitas", False)
    except Exception as e:
        ck("komunitas fetch", False, str(e))
    try:
        r, raw = fetch(WORKER + "/api/alerts")
        arr = json.loads(raw)
        ck("api alerts disclaimer", all(a.get("disclaimer") and a.get("official") is False for a in arr) if arr else True)
    except Exception as e:
        ck("api alerts", False, str(e))
    fails = [c for c in checks if not c["ok"]]
    safe = not any(c["name"].startswith(("BMKG", "relay", "komunitas")) and ("aman" in c["name"] or "jahat" in c["name"] or "sender" in c["name"]) and not c["ok"] for c in checks)
    now = datetime.now(timezone(timedelta(hours=7)))
    (D / "cap_test.json").write_text(json.dumps({"generated": now.isoformat(), "safe": safe, "checks": checks}, indent=2), encoding="utf-8")
    L = ["# CAP Safety & Validity Test — " + now.strftime("%d %b %Y %H:%M WIB"), "",
         "**Status: %s** · %d/%d lulus" % ("AMAN ✅" if safe else "PERIKSA ⚠️", len(checks) - len(fails), len(checks)), "",
         "| Check | Hasil | Detail |", "|---|---|---|"]
    L += ["| %s | %s | %s |" % (c["name"], "✅" if c["ok"] else "❌", c["detail"]) for c in checks]
    Path("CAP_TEST.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("[ok] cap test: %d/%d lulus, safe=%s" % (len(checks) - len(fails), len(checks), safe))
    return 0 if safe else 1

if __name__ == "__main__":
    raise SystemExit(main())
