#!/usr/bin/env python3
"""Render ADOPT.md dari adopt.json (key -> {adopter, github, since})."""
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
def load(p, d):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception: return d
def main():
    ad = load("adopt.json", {})
    st = load("status.json", {"streams": []})
    names = {s["key"]: s["name"] for s in st["streams"]}
    wib = datetime.now(timezone(timedelta(hours=7))).strftime("%d %b %Y")
    L = ["# 🤝 Adopsi Kamera — " + wib, "",
         "Warga yang mengadopsi kamera jadi steward: lapor gangguan, verifikasi, dapat kredit.", "",
         "| Kamera | Adopter | Sejak |", "|---|---|---|"]
    for k, v in ad.items():
        L.append("| " + names.get(k, k) + " | [" + v.get("adopter", "?") + "](https://github.com/" + v.get("github", "") + ") | " + v.get("since", "—") + " |")
    if not ad: L.append("| _belum ada_ | | |")
    L += ["", "Mau adopsi? Buka issue **Adopsi Kamera**; maintainer menambahkanmu ke `adopt.json`.", ""]
    Path("ADOPT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("[✓] ADOPT.md")
if __name__ == "__main__":
    main()
