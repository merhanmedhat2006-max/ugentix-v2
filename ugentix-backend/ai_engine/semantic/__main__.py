"""Demo run: ``python -m ai_engine.semantic``.

Prints the capability report, which embedding backend was used, a retrieval example, the contradictions
between two disagreeing sources, and the segments the evidence falls into. The evidence below is clearly
labelled example data on example.com/example.org URLs - it is a fixture for showing the wiring, not a
market finding.
"""
from __future__ import annotations

import json

from .capabilities import capability_report
from .contradiction import contradiction_report
from .embeddings import fit_backend
from .evidence import EvidenceItem, EvidenceStore
from .segmentation import segment_texts

FIXTURES = [
    EvidenceItem(claim="The Pro plan costs $9 per month on the pricing page",
                 source_url="https://example.com/pricing", retrieved_at="2026-12-01", confidence=0.9,
                 status="verified", metric="price", value=9.0, segment="students", source_type="pricing_page"),
    EvidenceItem(claim="A review says the Pro plan costs $19 per month",
                 source_url="https://example.org/review-pro-plan", retrieved_at="2026-11-02", confidence=0.6,
                 status="inferred", limitations=["one blog post, not checked against the pricing page"],
                 metric="price", value=19.0, segment="students", source_type="review"),
    EvidenceItem(claim="Students keep asking for a cheaper plan and a student discount",
                 source_url="https://example.org/forum/students", retrieved_at="2026-11-20", confidence=0.55,
                 status="inferred", limitations=["one public forum thread"], segment="students"),
    EvidenceItem(claim="An affordable student tier would decide it for a tight student budget",
                 source_url="https://example.org/forum/budget", retrieved_at="2026-11-22", confidence=0.5,
                 status="inferred", limitations=["self-selected forum users"], segment="students"),
    EvidenceItem(claim="Enterprise buyers require single sign-on and audit logs for compliance",
                 source_url="https://example.org/blog/enterprise-sso", retrieved_at="2026-11-28",
                 confidence=0.7, status="inferred", limitations=["vendor blog"], segment="teams"),
    EvidenceItem(claim="Our security team will not approve a tool without SSO and audit logs",
                 source_url="https://example.org/review/security", retrieved_at="2026-11-30", confidence=0.65,
                 status="inferred", limitations=["one review"], segment="teams"),
    EvidenceItem(claim="The pricing page does not show a price until the checkout step",
                 source_url="https://example.com/pricing", retrieved_at="2026-12-01", confidence=0.95,
                 status="verified", source_type="pricing_page"),
]


def main() -> None:
    print(capability_report().text_report())
    print()

    store = EvidenceStore(FIXTURES)
    backend = fit_backend([item.claim for item in store])
    print(f"Embedding backend: {backend.info.summary()}")
    print(f"Evidence: {json.dumps(store.stats(), ensure_ascii=False)}")
    print()

    print("Retrieval for 'does the page show a price?'")
    for hit in store.search("does the page show a price?", k=3, backend=backend):
        print(f"  {hit.score:.3f}  {hit.text}  [{hit.metadata['source_url']}]")
    print()

    report = contradiction_report(store.all(), backend=backend)
    print(f"Contradictions: {report['by_kind']} (needs review: {report['needs_human_review']})")
    for contradiction in report["contradictions"]:
        print(f"  {contradiction['kind']}/{contradiction['severity']}: {contradiction['rationale']}")
        print(f"    suggested: {contradiction['preferred_id']} - {contradiction['preferred_reason']}")
    print()

    result = segment_texts([item.claim for item in store], ids=[item.id for item in store], backend=backend)
    print(f"Segmentation: method={result.method}, noise={result.noise_count}")
    for segment in result.segments:
        print(f"  {segment.id} [{segment.label}] size={segment.size} confidence={segment.confidence}")
    print()
    print("ICP hypotheses (inferred, with limits):")
    print(json.dumps(result.icp_hypotheses(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
