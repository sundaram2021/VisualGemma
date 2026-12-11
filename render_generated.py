"""Render Nebius-generated candidates in the sandbox (denylist-gated).

Only rows that pass the static checks (AST, generated-detail rules, sandbox
denylist) are rendered, inside the caller's offline container. Also renders
the two pilot anchor scenes so judge calibration has its anchors in the same
render directory. Output candidates file (generated rows + anchors) is what
the judge step consumes; pipeline export still enforces source approval, so
nebius-pilot rows stay staged until their output-use terms are confirmed.
"""
import argparse
import ast
import sys
from pathlib import Path

from evaluate import denylist_status
from generate import check_generated_details
from pipeline import index, read_jsonl, write_jsonl
from render_pilot import render_one

ANCHORS = ("coin-relative-frequency", "stack-push-pop")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--anchors", type=Path, default=Path("candidates.jsonl"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if __import__("os").environ.get("VG_IN_SANDBOX") != "1":
        sys.exit("refused: set VG_IN_SANDBOX=1 only inside the offline render container")
    generated = read_jsonl(args.candidates)
    anchor_rows = {r["id"]: r for r in read_jsonl(args.anchors)}
    staged = []
    for row in generated:
        try:
            ast.parse(row["code"])
            check_generated_details(row)
        except (SyntaxError, ValueError, KeyError, TypeError) as error:
            print(f"{row.get('id')}: rejected ({error})", flush=True)
            continue
        denial = denylist_status(row["code"])
        if denial:
            print(f"{row['id']}: rejected ({denial})", flush=True)
            continue
        staged.append(row)
    render_rows = staged + [anchor_rows[a] for a in ANCHORS if a in anchor_rows]
    args.out.mkdir(parents=True, exist_ok=False)
    receipts = []
    for row in render_rows:
        receipt = render_one(row, args.out / row["id"])
        receipts.append(receipt)
        print(f"{row['id']}: success={receipt.get('success')}", flush=True)
    write_jsonl(args.out / "renders.jsonl", receipts)
    write_jsonl(args.out / "candidates.jsonl", render_rows)
    print({"staged": len(staged), "rendered": sum(r.get("success") is True for r in receipts)})


if __name__ == "__main__":
    main()
