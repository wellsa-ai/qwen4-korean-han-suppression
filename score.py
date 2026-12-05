#!/usr/bin/env python3
"""Stage 2: regex check. Counts Han characters in each answer body and writes
regex-stage2.tsv and summary.tsv. The answers are not modified.

Excluded from the body: fenced/indented code blocks, Markdown block quotes,
paired inline quotations, whitespace, and any Han character that appears in the
question itself.

Usage: score.py questions.tsv NAME=results.jsonl [NAME=results.jsonl ...] [--outdir DIR]
"""
import argparse
import csv
import json
import re
from pathlib import Path

from common import HAN

FENCE = re.compile(r'(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?(?:^ {0,3}\1[`~]*[^\S\n]*(?:\n|$)|\Z)')
BLOCK = re.compile(r'(?m)^ {0,3}>[^\n]*(?:\n|$)')
INDENT = re.compile(r'(?m)^(?: {4}|\t)[^\n]*(?:\n|$)')
QUOTES = re.compile(r'“[^”\n]*”|‘[^’\n]*’|「[^」\n]*」|『[^』\n]*』|«[^»\n]*»|"[^"\n]*"|(?<!\w)\x27[^\x27\n]*\x27(?!\w)')


def body(text, prompt):
    for pattern in (FENCE, BLOCK, INDENT, QUOTES):
        text = pattern.sub('', text)
    exclude = set(HAN.findall(prompt))
    return ''.join(c for c in text if not c.isspace() and c not in exclude)


assert HAN.findall(body('가 漢\n>字\n```\n漢\n```\n「木」\n王', '王')) == ['漢']

CATEGORIES = ('전체', '일상', '업무 메일', '기술 설명', '법령 요약')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("questions")
    ap.add_argument("conditions", nargs="+", help="NAME=results.jsonl")
    ap.add_argument("--outdir", default=".")
    a = ap.parse_args()
    outdir = Path(a.outdir)
    pairs = [row.split('\t', 2) for row in Path(a.questions).read_text(encoding='utf8').splitlines()]
    groups = {}
    with (outdir / 'regex-stage2.tsv').open('w', newline='', encoding='utf8') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['condition', 'id', 'category', 'regex_state', 'han_count', 'denominator_nonspace',
                    'han_characters', 'finish', 'error'])
        for spec in a.conditions:
            key, path = spec.split('=', 1)
            rows = [json.loads(l) for l in Path(path).read_text(encoding='utf8').splitlines()]
            assert [r['id'] for r in rows] == [p[0] for p in pairs], key
            records = []
            for (qid, cat, prompt), row in zip(pairs, rows):
                answer = row.get('answer')
                valid = isinstance(answer, str) and bool(answer.strip()) and not row.get('error')
                b = body(answer, prompt) if valid else ''
                chars = HAN.findall(b)
                records.append((cat, valid, len(b), len(chars), row.get('finish')))
                w.writerow([key, qid, cat, 'HIT' if chars else 'CLEAR' if valid else 'NO_ANSWER', len(chars), len(b),
                            ''.join(chars), row.get('finish', ''), row.get('error', '')])
            groups[key] = records
    with (outdir / 'summary.tsv').open('w', newline='', encoding='utf8') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['condition', 'category', 'valid', 'n', 'answers_with_han', 'answer_percent', 'han_chars',
                    'body_chars', 'char_percent', 'length_truncated'])
        for k, rows in groups.items():
            for cat in CATEGORIES:
                rs = [r for r in rows if cat == '전체' or r[0] == cat]
                usable = [r for r in rs if r[1]]
                hit = sum(r[3] > 0 for r in usable)
                n = len(usable)
                counts = sum(r[3] for r in usable)
                den = sum(r[2] for r in usable)
                w.writerow([k, cat, n, len(rs), hit, f'{100*hit/n:.4f}' if n else '', counts, den,
                            f'{100*counts/den:.6f}' if den else '', sum(r[4] == 'length' for r in usable)])


if __name__ == "__main__":
    main()
