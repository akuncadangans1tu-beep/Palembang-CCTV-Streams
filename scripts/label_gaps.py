#!/usr/bin/env python3
"""Buat issue 'good first issue' untuk tiap area GAPS yang belum tercakup (dedupe by judul)."""
import os, re, json, urllib.request
TOKEN = os.environ.get("GITHUB_TOKEN"); REPO = os.environ.get("GITHUB_REPOSITORY", "owner/repo")
API = f"https://api.github.com/repos/{REPO}"
def gh(m, p, b=None):
    r = urllib.request.Request(API + p, data=json.dumps(b).encode() if b else None,
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json", "Content-Type": "application/json"}, method=m)
    return json.load(urllib.request.urlopen(r, timeout=30))
def main():
    if not TOKEN: return 1
    gaps = open("GAPS.md", encoding="utf-8").read() if os.path.exists("GAPS.md") else ""
    items = re.findall(r"- \[ \] \*\*(.+?)\*\*", gaps)
    open_issues = gh("GET", "/issues?state=open&per_page=100")
    titles = {i["title"] for i in open_issues}
    for name in items:
        t = f"[Good First Issue] Tambah kamera: {name}"
        if t in titles: continue
        gh("POST", "/issues", {"title": t, "labels": ["good first issue", "help wanted"],
            "body": f"Area **{name}** belum punya kamera di playlist.\n\nTugas: cari CCTV publik resmi di area ini, buka issue `Usul Kamera` dengan URL .m3u8, atau PR tambah entri manual.\nCocok untuk kontributor pertama. 🙌"})
        print("[+] issue:", t)
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
