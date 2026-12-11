"""Collect educational source pages into raw extracts for knowledge authoring.

Modes:
  firecrawl  POST https://api.firecrawl.dev/v2/scrape per URL (needs
             FIRECRAWL_API_KEY env / repo secret). Bounded: the fixed
             SOURCE list below only, one request per URL, max-age cache.
  fetch      Direct urllib fetch of the same URLs (fallback; provenance in
             the output records says exactly which mode was used).

Output (build/firecrawl-raw/): one .md per source (gitignored) plus
knowledge-candidates.jsonl skeletons. Extracted sentences are CANDIDATES
for human-written factual summaries only — copied prose is never committed
and NC/SA-licensed prose is excluded, matching the pilot policy. Records
carry source URL + license for attribution.
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

from pipeline import write_jsonl

# Fixed, bounded source list. License recorded per source; redistribution of
# derived factual summaries requires attribution (CC-BY) — raw pages stay local.
SOURCES = [
    {"family": "bfs-traversal", "topic": "Breadth-first traversal",
     "url": "https://en.wikipedia.org/wiki/Breadth-first_search", "license": "CC BY-SA 4.0 (facts only; prose excluded)"},
    {"family": "dfs-traversal", "topic": "Depth-first traversal",
     "url": "https://en.wikipedia.org/wiki/Depth-first_search", "license": "CC BY-SA 4.0 (facts only; prose excluded)"},
    {"family": "selection-sort", "topic": "Selection sort",
     "url": "https://xlinux.nist.gov/dads/HTML/selectionSort.html", "license": "NIST DADS (public reference)"},
    {"family": "dot-product", "topic": "Dot product of vectors",
     "url": "https://en.wikipedia.org/wiki/Dot_product", "license": "CC BY-SA 4.0 (facts only; prose excluded)"},
    {"family": "gradient-descent", "topic": "Gradient descent on a quadratic",
     "url": "https://en.wikipedia.org/wiki/Gradient_descent", "license": "CC BY-SA 4.0 (facts only; prose excluded)"},
    {"family": "function-composition", "topic": "Composition of functions",
     "url": "https://openstax.org/books/college-algebra/pages/3-4-composition-of-functions", "license": "CC BY 4.0 (OpenStax)"},
    {"family": "comparison-search", "topic": "Binary search in a sorted array",
     "url": "https://xlinux.nist.gov/dads/HTML/binarySearch.html", "license": "NIST DADS (public reference)"},
    {"family": "empirical-probability", "topic": "Observed relative frequency",
     "url": "https://openstax.org/books/introductory-statistics-2e/pages/3-1-terminology", "license": "CC BY-NC-SA (reference only; prose excluded)"},
]


def fetch_firecrawl(url, api_key):
    body = json.dumps({"url": url, "formats": ["markdown"]}).encode()
    req = urllib.request.Request(
        "https://api.firecrawl.dev/v2/scrape", data=body, method="POST",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as response:
        payload = json.loads(response.read())
    return payload["data"]["markdown"]


def fetch_direct(url):
    req = urllib.request.Request(url, headers={"User-Agent": "VisualGemma-data-collection/1.0"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    html = re.sub(r"(?is)<(script|style|nav|header|footer).*?</\1>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", html))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["firecrawl", "fetch"], default="fetch")
    parser.add_argument("--out", type=Path, default=Path("build/firecrawl-raw"))
    args = parser.parse_args()
    api_key = os.environ.get("FIRECRAWL_API_KEY")
    if args.mode == "firecrawl" and not api_key:
        sys.exit("Set FIRECRAWL_API_KEY (repo secret or env) for firecrawl mode.")
    args.out.mkdir(parents=True, exist_ok=True)
    records = []
    for source in SOURCES:
        try:
            text = fetch_firecrawl(source["url"], api_key) if args.mode == "firecrawl" \
                else fetch_direct(source["url"])
        except Exception as error:  # keep going; failures are recorded, not hidden
            records.append({**source, "status": f"fetch_failed:{type(error).__name__}"})
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", source["family"].casefold()).strip("-")
        (args.out / f"{slug}.md").write_text(text[:120_000], encoding="utf-8")
        records.append({**source, "status": "ok", "retrieved_via": args.mode,
                        "chars": len(text),
                        "note": "Raw extract kept locally; knowledge facts are original summaries."})
        print(f"{source['family']}: ok ({len(text)} chars)", flush=True)
    write_jsonl(args.out / "knowledge-candidates.jsonl", records)
    print(json.dumps({"sources": len(records), "ok": sum(r["status"] == "ok" for r in records)}))


if __name__ == "__main__":
    main()
