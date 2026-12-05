"""Shared helpers: HTTP JSON request and the Han-character regex."""
import json
import os
import re
import urllib.request

DEFAULT_SERVER = os.environ.get("LLM_SERVER", "http://127.0.0.1:8080")
DEFAULT_MODEL = os.environ.get("LLM_MODEL", "qwen4:35b-a3b")
# CJK Unified Ideographs Extension A, CJK Unified Ideographs, CJK Compatibility Ideographs
HAN = re.compile(r"[㐀-䶿一-鿿豈-﫿]")


def request(base, path, body=None, timeout=60):
    data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode() if body is not None else None
    req = urllib.request.Request(base.rstrip("/") + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout) as res:
        return json.load(res)
