"""Command line entry point: ``python -m ai_engine.market [--capabilities] [--query ...] [--url ...]``.

Prints the capability report by default. With ``--url`` it reads those pages and prints the evidence it stored;
with ``--query`` it searches (when a provider is configured) and prints the hits. Nothing is ever printed that
was not returned by a provider or read from a page.
"""
from __future__ import annotations

import argparse
import json
import sys

from .client import MarketBrief, MarketIntelligence


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ai_engine.market",
                                     description="UGENTIX market intelligence: capabilities, search, page reading")
    parser.add_argument("--capabilities", action="store_true", help="print the capability report and exit")
    parser.add_argument("--query", action="append", default=[], help="search query (repeatable)")
    parser.add_argument("--url", action="append", default=[], help="page URL to read (repeatable)")
    parser.add_argument("--product", default="", help="product name for the brief")
    parser.add_argument("--category", default="", help="category for the brief")
    parser.add_argument("--max-sources", type=int, default=8, help="cap on pages read (default 8)")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--markdown", action="store_true",
                        help="print the report with inline source references and a numbered source list")
    args = parser.parse_args(argv)

    client = MarketIntelligence()
    try:
        if args.capabilities or (not args.query and not args.url):
            print(client.capabilities().text_report())
            if not args.query and not args.url:
                return 0

        if args.url:
            brief = MarketBrief(product=args.product, category=args.category, max_sources=args.max_sources)
            report = client.research_from_urls(args.url, brief=brief)
        else:
            brief = MarketBrief(product=args.product, category=args.category, queries=args.query,
                                max_sources=args.max_sources)
            report = client.research(brief)

        if args.json:
            print(report.to_json())
            return 0
        if args.markdown:
            from .render import render_markdown

            print(render_markdown(report))
            return 0
        for line in report.summary_lines():
            print(line)
        for source in report.sources:
            print(f"  [{source.status}] {source.url} ({source.evidence_count} items) {source.reason}".rstrip())
        for item in report.evidence[:20]:
            print(f"  {item.status:8s} {item.confidence:.2f} {item.source_url} :: {item.claim[:110]}")
        return 0
    finally:
        client.close()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
