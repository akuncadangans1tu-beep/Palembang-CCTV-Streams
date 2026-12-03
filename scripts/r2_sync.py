#!/usr/bin/env python3
"""Upload thumbs + arsip mingguan ke Cloudflare R2. Output: data/r2_urls.json."""
import os, json, glob
import boto3
from botocore.config import Config

ACC = os.environ.get("R2_ACCOUNT_ID", "")
KEY = os.environ.get("R2_ACCESS_KEY_ID", "")
SEC = os.environ.get("R2_SECRET_ACCESS_KEY", "")
BUCKET = os.environ.get("R2_BUCKET", "palembang-cctv-thumbs")
PUB = os.environ.get("R2_PUBLIC_BASE", "").rstrip("/")

def main():
    if not (ACC and KEY and SEC):
        print("[!] R2 secrets belum diset; skip."); return 0
    s3 = boto3.client("s3", endpoint_url=f"https://{ACC}.r2.cloudflarestorage.com",
                      aws_access_key_id=KEY, aws_secret_access_key=SEC,
                      config=Config(signature_version="s3v4"))
    urls, n = {}, 0
    for f in glob.glob("thumbs/*.jpg"):
        k = "thumbs/" + os.path.basename(f)
        s3.upload_file(f, BUCKET, k, ExtraArgs={"ContentType": "image/jpeg"})
        n += 1
        if PUB: urls[os.path.basename(f)[:-4]] = PUB + "/" + k
    for f in glob.glob("data/thumbs-archive/*/*.jpg"):
        parts = f.split(os.sep)
        k = f"archive/{parts[-2]}/{parts[-1]}"
        s3.upload_file(f, BUCKET, k, ExtraArgs={"ContentType": "image/jpeg"})
        n += 1
    os.makedirs("data", exist_ok=True)
    open("data/r2_urls.json", "w").write(json.dumps(urls, indent=2))
    print(f"[ok] R2: {n} file diunggah")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
