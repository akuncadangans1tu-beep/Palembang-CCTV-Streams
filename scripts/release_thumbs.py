#!/usr/bin/env python3
"""Upload semua thumbnail ke GitHub Release rolling (tag: thumbs-latest). Output: data/thumb_urls.json."""
import os, json, glob, urllib.request

TOKEN = os.environ.get("GITHUB_TOKEN", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "owner/repo")
API = f"https://api.github.com/repos/{REPO}"
TAG = "thumbs-latest"

def req(method, path, body=None, ctype=None):
    r = urllib.request.Request(API + path, data=body,
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
                 "User-Agent": "release-thumbs/1.0", **({"Content-Type": ctype} if ctype else {})}, method=method)
    try:
        with urllib.request.urlopen(r, timeout=120) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        return e.code, (json.loads(e.read()) if e.read else {})

def main():
    if not TOKEN:
        print("[!] GITHUB_TOKEN tidak ada; skip."); return 0
    st, rel = req("GET", f"/releases/tags/{TAG}")
    if st == 404:
        st, rel = req("POST", "/releases", json.dumps({"tag_name": TAG, "name": "Thumbnail archive (rolling)",
                      "body": "Arsip thumbnail CCTV terbaru. Diperbarui otomatis tiap minggu.", "draft": False, "prerelease": False}).encode(), "application/json")
        if st not in (200, 201):
            print("[!] gagal buat release:", st, rel); return 1
    urls, n = {}, 0
    for f in glob.glob("thumbs/*.jpg"):
        name = os.path.basename(f)
        # hapus asset lama dengan nama sama
        for a in rel.get("assets", []):
            if a["name"] == name:
                req("DELETE", f"/releases/assets/{a['id']}")
        with open(f, "rb") as fh:
            data = fh.read()
        up = rel["upload_url"].split("{?")[0] + f"?name={name}"
        r = urllib.request.Request(up, data=data,
            headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "image/jpeg",
                     "User-Agent": "release-thumbs/1.0", "Content-Length": str(len(data))}, method="POST")
        try:
            with urllib.request.urlopen(r, timeout=180) as resp:
                j = json.loads(resp.read())
                urls[name[:-4]] = j["browser_download_url"]; n += 1
        except Exception as e:
            print("[warn] upload gagal:", name, e)
        # refresh daftar asset setelah upload
        _, rel = req("GET", f"/releases/{rel['id']}")
    os.makedirs("data", exist_ok=True)
    open("data/thumb_urls.json", "w").write(json.dumps(urls, indent=2))
    print(f"[ok] release thumbs: {n} file")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
