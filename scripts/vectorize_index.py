#!/usr/bin/env python3
"""Trigger re-index semantic search di Worker (binding AI + VECTORIZE)."""
import os, json, urllib.request
u = os.environ["WORKER_BASE"].rstrip("/") + "/api/reindex"
req = urllib.request.Request(u, headers={"X-Admin-Token": os.environ["ADMIN_TOKEN"]}, method="POST")
print(json.load(urllib.request.urlopen(req, timeout=600)))
