#!/usr/bin/env python3
"""Send the 60 questions to a server and write one JSON line per answer.

  llamacpp   : OpenAI-compatible /v1/chat/completions (llama.cpp server)
  ollama     : /api/chat (Ollama)

Optional --bias IDS.json adds logit_bias=-100 for every id in the list
(llama.cpp only).

Example:
  python3 bench.py llamacpp questions.tsv out-suppressed.jsonl --bias han-token-ids.json
"""
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError

from common import DEFAULT_MODEL, DEFAULT_SERVER, request

SYSTEM = "한국어로 답해 주세요. 요청한 형식을 지키고, 분량 지시가 없으면 세 문장 안으로 답해 주세요."


def measure(rows, kind, base, model, out, bias=None):
    for qid, cat, prompt in rows:
        start = time.monotonic()
        record = dict(id=qid, category=cat, start_utc=datetime.now(timezone.utc).isoformat())
        messages = [dict(role="system", content=SYSTEM), dict(role="user", content=prompt)]
        try:
            if kind == "ollama":
                response = request(base, "/api/chat", dict(
                    model=model, messages=messages, stream=False, think=False,
                    options=dict(temperature=0, seed=37, num_predict=256)))
                m = response["message"]
                record.update(answer=m["content"], reasoning=m.get("thinking", ""),
                              finish=response.get("done_reason"), tokens=response.get("eval_count"))
            else:
                body = dict(model=model, messages=messages, stream=False, temperature=0, seed=37,
                            max_tokens=256, chat_template_kwargs=dict(enable_thinking=False))
                if bias is not None:
                    body["logit_bias"] = bias
                response = request(base, "/v1/chat/completions", body)
                c = response["choices"][0]
                m = c["message"]
                record.update(answer=m["content"], reasoning=m.get("reasoning_content", ""),
                              finish=c.get("finish_reason"),
                              tokens=response.get("usage", {}).get("completion_tokens"))
        except HTTPError as e:
            record["error"] = f"HTTP {e.code}: " + e.read(1000).decode(errors="replace")
        except Exception as e:
            record["error"] = str(e)
        record["elapsed_ms"] = round((time.monotonic() - start) * 1000)
        print(json.dumps(record, ensure_ascii=True), file=out, flush=True)
        time.sleep(0.10)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["llamacpp", "ollama"])
    ap.add_argument("questions")
    ap.add_argument("output")
    ap.add_argument("--server", default=DEFAULT_SERVER, help="server URL (env LLM_SERVER, default %(default)s)")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="model name (env LLM_MODEL, default %(default)s)")
    ap.add_argument("--bias", help="JSON list of token ids to suppress with logit_bias=-100")
    a = ap.parse_args()

    rows = [l.split("\t", 2) for l in Path(a.questions).read_text(encoding="utf8").splitlines()]
    if len(rows) != 60 or len({r[0] for r in rows}) != 60:
        raise ValueError("expected 60 unique questions")
    bias = None
    if a.bias:
        if a.kind != "llamacpp":
            raise SystemExit("--bias is only supported with llamacpp")
        bias = {str(i): -100 for i in json.loads(Path(a.bias).read_text(encoding="utf8"))}
    with Path(a.output).open("x", encoding="utf8") as out:
        measure(rows, a.kind, a.server, a.model, out, bias)


if __name__ == "__main__":
    main()
