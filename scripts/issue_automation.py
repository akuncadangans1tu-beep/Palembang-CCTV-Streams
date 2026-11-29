#!/usr/bin/env python3
"""Otomasi issue: usul kamera baru (verifikasi->tambah->tutup) & hapus stream (verifikasi->hapus/tolak->tutup).
Butuh GITHUB_TOKEN + permissions contents:write, issues:write."""
import os, re, json, sys, subprocess, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from update_streams import parse_m3u, write_m3u, check, stable, logo, UA, referer

TOKEN = os.environ.get("GITHUB_TOKEN")
REPO = os.environ.get("GITHUB_REPOSITORY", "owner/repo")
API = f"https://api.github.com/repos/{REPO}"
PLAYLIST = "streams.m3u8"
BLOCKLIST = "scripts/blocklist.json"
MARKER = "<!-- cctv-issue-check -->"

def gh(method, path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
                 "User-Agent": "cctv-issue-automation", "Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def get_field(body, label):
    m = re.search(r"###\s*" + re.escape(label) + r"\s*\n+([^\n#]+)", body)
    return m.group(1).strip() if m else ""

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "kamera"

def load_block():
    try: return json.loads(open(BLOCKLIST, encoding="utf-8").read())
    except Exception: return {"urls": [], "keys": []}

def save_block(b):
    os.makedirs(os.path.dirname(BLOCKLIST), exist_ok=True)
    open(BLOCKLIST, "w", encoding="utf-8").write(json.dumps(b, indent=2))

def git_commit(msg):
    subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
    subprocess.run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=True)
    subprocess.run(["git", "add", PLAYLIST, BLOCKLIST], check=True)
    r = subprocess.run(["git", "diff", "--cached", "--quiet"])
    if r.returncode == 0: return False
    subprocess.run(["git", "commit", "-m", msg], check=True)
    subprocess.run(["git", "pull", "--rebase", "origin", "main"], capture_output=True)
    subprocess.run(["git", "push"], check=True)
    return True

def comment(num, text):
    gh("POST", f"/issues/{num}/comments", {"body": text})

def close(num, reason):
    gh("PATCH", f"/issues/{num}", {"state": "closed", "state_reason": reason})

def has_marker_comment(num, status):
    cs = gh("GET", f"/issues/{num}/comments?per_page=100")
    return any(MARKER in (c.get("body") or "") and status in c["body"] for c in cs)

def handle_usul(it):
    num = it["number"]; body = it.get("body") or ""
    urls = re.findall(r'https?://[^\s"<>]+?\.m3u8[^\s"<>]*', body)
    if not urls:
        comment(num, f"{MARKER}\n❌ Tidak menemukan URL `.m3u8` di issue ini."); close(num, "not_planned"); return
    url = urls[0]
    es = parse_m3u(PLAYLIST)
    if any(e["url"] == url for e in es):
        comment(num, f"{MARKER}\nℹ️ Link `{url}` **sudah ada** di playlist. Issue ditutup."); close(num, "completed"); return
    if not stable(url):
        comment(num, f"{MARKER}\n🚫 URL diblokir (host privat/invalid/bertoken): `{url}`."); close(num, "not_planned"); return
    ok, reason, _ = check(url)
    if not ok:
        if not has_marker_comment(num, "GAGAL"):
            comment(num, f"{MARKER}\n❌ **Cek otomatis GAGAL** — `{url}`\nAlasan: {reason}\nPerbaiki URL lalu edit issue ini agar dicek ulang.")
        return
    name = get_field(body, "Nama Kamera") or slug(url)
    group = get_field(body, "Wilayah") or "Palembang"
    key = "manual-" + slug(name)
    i = 2
    while any(e["key"] == key for e in es): key = f"manual-{slug(name)}-{i}"; i += 1
    es.append({"attrs": {"tvg-id": key, "tvg-logo": logo(key), "group-title": group.title(),
                         "tvg-country": "ID", "tvg-language": "Indonesian"},
               "name": name, "extra": [f"#EXTVLCOPT:http-user-agent={UA}", f"#EXTVLCOPT:http-referrer={referer(url)}"],
               "url": url, "key": key})
    write_m3u(PLAYLIST, es)
    git_commit(f"feat: tambah kamera manual {name} (issue #{num})")
    comment(num, f"{MARKER}\n✅ **DITAMBAH** ke playlist sebagai `{key}` (grup {group.title()}).\nLink lolos cek otomatis. Commit & push selesai. Terima kasih kontribusinya! 🙏")
    close(num, "completed")

def handle_hapus(it):
    num = it["number"]; body = it.get("body") or ""
    urls = re.findall(r'https?://[^\s"<>]+?\.m3u8[^\s"<>]*', body)
    if not urls:
        comment(num, f"{MARKER}\n❌ Tidak menemukan URL `.m3u8` di issue ini."); close(num, "not_planned"); return
    url = urls[0]
    es = parse_m3u(PLAYLIST)
    target = next((e for e in es if e["url"] == url), None)
    if target is None:
        comment(num, f"{MARKER}\nℹ️ URL `{url}` **tidak ditemukan** di playlist. Issue ditutup."); close(num, "not_planned"); return
    ok, reason, _ = check(url)
    if ok:
        comment(num, f"{MARKER}\n🟢 Link `{url}` **masih AKTIF** (cek: {reason}). Penghapusan ditolak. Issue ditutup sebagai *not planned*.")
        close(num, "not_planned"); return
    blk = load_block()
    if target["key"].startswith(("plb-", "oc-", "atcs-")):
        if url not in blk["urls"]: blk["urls"].append(url)
        if target["key"] not in blk["keys"]: blk["keys"].append(target["key"])
        save_block(blk)
    es = [e for e in es if e["url"] != url]
    write_m3u(PLAYLIST, es)
    git_commit(f"fix: hapus kamera mati {target['name']} (issue #{num})")
    note = " (ditambah ke blocklist agar tidak auto-add ulang)" if target["key"].startswith(("plb-", "oc-", "atcs-")) else ""
    comment(num, f"{MARKER}\n✅ **DIHAPUS** dari playlist: `{target['name']}`.\nVerifikasi: link mati ({reason}).{note} Commit & push selesai.")
    close(num, "completed")

def main():
    if not TOKEN: print("[!] GITHUB_TOKEN tidak ada"); return 1
    issues = gh("GET", "/issues?state=open&per_page=100")
    for it in issues:
        if "pull_request" in it: continue
        labels = [l["name"] for l in it.get("labels", [])]
        title = it["title"]
        if title.startswith("[Usul Kamera]") or "kamera-baru" in labels:
            handle_usul(it); print(f"#{it['number']}: usul diproses")
        elif title.startswith("[Hapus Stream]") or "hapus-stream" in labels:
            handle_hapus(it); print(f"#{it['number']}: hapus diproses")
    print("[✓] automasi issue selesai")
    return 0

if __name__ == "__main__":
    sys.exit(main())
