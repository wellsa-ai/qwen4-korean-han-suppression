#!/usr/bin/env python3
"""Read the vocabulary from a GGUF file and write the ids of every token whose
decoded text contains a Han character (U+3400-4DBF, U+4E00-9FFF, U+F900-FAFF).

Usage: extract_han_tokens.py --gguf MODEL.gguf [--server URL] [--out han-token-ids.json]

If --server is given, a sample of ids is checked against the server's
/detokenize endpoint and the vocabulary size against /v1/models.
"""
import argparse
import json
import struct
from pathlib import Path

from common import DEFAULT_SERVER, HAN, request

# GPT-2-style byte-to-Unicode table. Each piece is decoded byte by byte so that
# Han characters inside mixed pieces are found as well.
visible = list(range(33, 127)) + list(range(161, 173)) + list(range(174, 256))
mapped = visible + list(range(256, 256 + 256 - len(visible)))
inverse = dict(zip(map(chr, mapped), visible + [b for b in range(256) if b not in visible]))


def piece(t):
    try:
        return bytes(inverse[c] for c in t).decode("utf8", "ignore")
    except KeyError:
        return t


def read_vocab(path):
    with path.open("rb") as f:
        def get(fmt):
            return struct.unpack("<" + fmt, f.read(struct.calcsize("<" + fmt)))[0]

        def string():
            return f.read(get("Q")).decode("utf8")

        widths = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}

        def skip(t):
            if t in widths:
                f.seek(widths[t], 1)
            elif t == 8:
                f.seek(get("Q"), 1)
            elif t == 9:
                elem, n = get("I"), get("Q")
                if elem in widths:
                    f.seek(n * widths[elem], 1)
                else:
                    for _ in range(n):
                        skip(elem)
            else:
                raise ValueError(f"unknown type {t}")

        if f.read(4) != b"GGUF":
            raise ValueError("GGUF magic required")
        version = get("I")
        if version != 3:
            raise ValueError(f"GGUF v3 required, got {version}")
        get("Q")
        for _ in range(get("Q")):
            k, t = string(), get("I")
            if k == "tokenizer.ggml.tokens":
                if t != 9 or get("I") != 8:
                    raise ValueError("token list has unexpected type")
                return [string() for _ in range(get("Q"))]
            skip(t)
    raise ValueError("vocabulary missing")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gguf", required=True, help="path to the GGUF model file (read-only)")
    ap.add_argument("--server", default=None, help=f"optional llama.cpp server URL to verify against (e.g. {DEFAULT_SERVER})")
    ap.add_argument("--out", default="han-token-ids.json")
    a = ap.parse_args()

    vocab = read_vocab(Path(a.gguf))
    candidates = [(i, piece(t)) for i, t in enumerate(vocab) if HAN.search(piece(t))]
    if not candidates:
        raise ValueError("no Han tokens found")
    if a.server:
        n_vocab = request(a.server, "/v1/models")["data"][0]["meta"]["n_vocab"]
        if len(vocab) != n_vocab:
            raise ValueError("server vocabulary size mismatch")
        n = len(candidates)
        for k in (0, n // 10, n // 4, n // 2, 3 * n // 4, n - 1):
            i, p = candidates[k]
            got = request(a.server, "/detokenize", {"tokens": [i]})["content"]
            if got != p:
                raise ValueError(f"detokenize mismatch at id {i}")
    Path(a.out).write_text(json.dumps([i for i, _ in candidates], separators=(",", ":")), encoding="utf8")
    print(f"vocab {len(vocab)}  han tokens {len(candidates)}  -> {a.out}")


if __name__ == "__main__":
    main()
