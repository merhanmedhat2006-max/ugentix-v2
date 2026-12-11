"""How much a source is worth, so a report never dresses up a content farm as a finding.

A first-time reader should be able to trust the top of the claims list. That needs three things, and this module
supplies the first of them:

* a **tier** for each page - ``primary`` (the organisation that produced the data, or its own product page),
  ``trade`` (a publication or review site reporting on others), ``aggregator`` (a site that restates other
  people's numbers) and ``weak`` (keyword farms, template and coupon sites, pages that are mostly call-to-action
  and navigation);
* the **reasons** behind the tier, printed in the report so the judgement is visible rather than implied;
* a flag the renderer uses to order claims (strong sources first) and to mark the ones that rest on a weak page.

The signals are the page itself: its host, its structured data, whether it names the organisation behind each
figure, and how much of its text is chrome. No network call, nothing to keep up to date per site.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .htmlpage import HtmlPage, normalize_space
from .types import domain_of

PRIMARY = "primary"
TRADE = "trade"
AGGREGATOR = "aggregator"
WEAK = "weak"

TIER_LABEL = {
    PRIMARY: "primary source",
    TRADE: "trade publication",
    AGGREGATOR: "aggregator",
    WEAK: "weak source",
}

#: Organisations that publish the research themselves: standards bodies, research firms, and the vendors whose
#: own data is being quoted. A page here is the origin of its figures, not a restatement of them.
PRIMARY_PUBLISHERS = (
    "baymard.com", "nngroup.com", "pewresearch.org", "gartner.com", "forrester.com", "statista.com",
    "mckinsey.com", "bain.com", "deloitte.com", "pwc.com", "oecd.org", "worldbank.org", "europa.eu",
    "w3.org", "nist.gov", "gov.uk", "census.gov", "bls.gov", "europa.eu.int",
    "salesforce.com", "adobe.com", "figma.com", "stripe.com", "worldpay.com", "shopify.com",
    "google.com", "microsoft.com", "apple.com", "amazon.com", "meta.com", "cloudflare.com",
    "developer.mozilla.org", "web.dev", "chromium.org",
)

#: Publications and research desks that report on others' work with attribution, as opposed to a vendor blog
#: restating a statistic to sell its own product.
PUBLICATIONS = (
    "nngroup.com", "smashingmagazine.com", "uxmatters.com", "alistapart.com", "techcrunch.com", "wired.com",
    "theverge.com", "bbc.co.uk", "bbc.com", "nytimes.com", "ft.com", "economist.com", "reuters.com",
    "bloomberg.com", "wsj.com", "guardian.co.uk", "theguardian.com", "hbr.org", "sloanreview.mit.edu",
    "acm.org", "ieee.org", "arxiv.org", "sciencedirect.com", "springer.com", "nature.com",
)

#: Hosts whose business is republishing someone else's figures or selling something unrelated to the query.
WEAK_HOST_MARKERS = (
    "template", "coupon", "promo-code", "promocode", "voucher", "top10", "top-10", "best-", "cheap",
    "freebie", "quora.com", "pinterest.", "answers.", "slideshare", "scribd", "blogspot.", "wordpress.com",
    "weebly", "wixsite", "medium.com", "linkedin.com/pulse",
)

#: Phrases that are a page's own furniture: calls to action, legal links, menus, related-post rails.
CHROME_PATTERNS = re.compile(
    r"(generate your|download (?:the|your|our|free)|get (?:your|started|the|a) (?:free|quote|started|trial)|"
    r"sign up|subscribe|book a demo|request a demo|start (?:your )?free|try (?:it )?free|buy now|order now|"
    r"add to cart|free trial|free for|no credit card|contact (?:us|sales|support)|support policy|"
    r"refund policy|privacy policy|terms (?:&|and) conditions|cookie|all rights reserved|"
    r"related (?:posts|articles|reading)|you (?:may|might) also like|read more|share (?:this|on)|"
    r"follow us|newsletter|table of contents|skip to|back to top|log ?in|sign in|"
    r"tailored to your business|for your business|for your website|builds? buyer trust|"
    r"what['’]s new|knowledge base|contact & support|community|videos?$|"
    r"tell visitors|transparency kit|disclaimer|limit liability|clear return rules)",
    re.I,
)

#: A page that credits the organisation behind its numbers is reporting; one that never does is restating.
ATTRIBUTION = re.compile(
    r"\b(according to|per|based on|survey(?:ed)?|study|studies|research(?:ed)?|report(?:ed)?|institute|"
    r"benchmark|data from|source:|\(source)\b", re.I,
)

CTA = re.compile(
    r"\b(get started|sign up|book a demo|request a demo|try (?:it )?free|start free|buy now|order now|"
    r"subscribe|download (?:now|the|our)|free trial|talk to sales|contact sales|add to cart|shop now)\b", re.I,
)

RESEARCH_SCHEMA = ("article", "newsarticle", "blogposting", "report", "study", "scholarlyarticle",
                   "techarticle", "dataset")


@dataclass(frozen=True)
class SourceQuality:
    """One page's reliability, with the reasons a reader can check."""

    url: str
    tier: str
    score: float
    reasons: tuple[str, ...] = field(default_factory=tuple)

    @property
    def label(self) -> str:
        return TIER_LABEL.get(self.tier, self.tier)

    @property
    def is_weak(self) -> bool:
        return self.tier == WEAK

    @property
    def is_strong(self) -> bool:
        return self.tier in (PRIMARY, TRADE)

    def line(self) -> str:
        """``primary source (baymard.com publishes the research)`` - the label plus why."""
        why = "; ".join(self.reasons)
        return f"{self.label}" + (f" ({why})" if why else "")

    def as_dict(self) -> dict:
        return {"url": self.url, "tier": self.tier, "score": round(self.score, 3),
                "label": self.label, "reasons": list(self.reasons)}


def _host_matches(host: str, entries) -> str:
    for entry in entries:
        if host == entry or host.endswith("." + entry) or entry in host:
            return entry
    return ""


#: A short sentence that sells the page's own product: no figure, no source, and the vocabulary of a landing
#: page. On a vendor blog these outnumber the findings, and they are not evidence about the market.
PRODUCT_BLURB = re.compile(
    r"(boost|revenue|conversions?|customers?|carts?|bundle|plugin|add-?on|woocommerce|shopify|store|"
    r"sales|grow|growth|recover|optimis|optimiz|seamless|sleek|all-in-one|effortless|one-click|"
    r"built-in|integrat|dashboard|analytics|workflows?|funnele?s?)", re.I)


#: A page talking about itself ("this page has 130 of them", "our statistics page") is not reporting.
SELF_REFERENCE = re.compile(
    r"\b(this page|that page|our [a-z]{0,20} ?(?:page|guide|report|blog)|read our|see our|we didn'?t|we don'?t|"
    r"we have collected|in this (?:article|post|guide))\b", re.I)


def has_finding_signal(text: str) -> bool:
    """A finding carries a figure or names who produced it. Product prose carries neither."""
    if re.search(r"\d", text or ""):
        return True
    return bool(ATTRIBUTION.search(text or ""))


def looks_like_product_blurb(text: str) -> bool:
    """Short, numberless, unattributed, and full of landing-page vocabulary."""
    body = " ".join((text or "").split())
    if SELF_REFERENCE.search(body):
        return True
    if len(body) > 110 or has_finding_signal(body):
        return False
    return bool(PRODUCT_BLURB.search(body))


def _chrome_share(page: HtmlPage) -> float:
    sentences = [normalize_space(s) for s in page.sentences() if s.strip()]
    if not sentences:
        return 0.0
    chrome = sum(1 for s in sentences if CHROME_PATTERNS.search(s) or CTA.search(s))
    return chrome / len(sentences)


def _cta_density(page: HtmlPage) -> float:
    text = page.text or ""
    if not text:
        return 0.0
    hits = len(CTA.findall(text))
    return hits / max(1.0, len(text) / 1000.0)


def assess_source(url: str, page: HtmlPage | None = None) -> SourceQuality:
    """Tier one page by host, structured data, attribution and chrome density. No network, no per-site table."""
    host = domain_of(url or (page.url if page else ""))
    page = page or HtmlPage(url=url)
    reasons: list[str] = []

    publisher = _host_matches(host, PRIMARY_PUBLISHERS)
    weak_host = _host_matches(host, WEAK_HOST_MARKERS)
    schema = {t.lower() for t in page.json_ld_types}
    has_author = bool(page.meta.get("author") or page.meta.get("article:author"))
    has_date = bool(page.meta.get("article:published_time") or page.meta.get("datepublished") or
                    page.meta.get("date") or page.meta.get("og:updated_time"))
    attribution = len(ATTRIBUTION.findall(page.text or ""))
    chrome = _chrome_share(page)
    density = _cta_density(page)

    if publisher:
        reasons.append(f"{host} publishes this research itself")
        return SourceQuality(url=url, tier=PRIMARY, score=0.92, reasons=tuple(reasons))

    if weak_host:
        reasons.append(f"{host} is a template, coupon or keyword site rather than a research source")
        return SourceQuality(url=url, tier=WEAK, score=0.15, reasons=tuple(reasons))

    if chrome >= 0.5 and density >= 1.5:
        reasons.append(f"{round(chrome * 100)}% of its sentences are calls to action, menus or legal links")
        return SourceQuality(url=url, tier=WEAK, score=0.2, reasons=tuple(reasons))

    if density >= 4.0:
        reasons.append(f"{density:.1f} calls to action per 1,000 characters")
        return SourceQuality(url=url, tier=WEAK, score=0.25, reasons=tuple(reasons))

    publication = _host_matches(host, PUBLICATIONS)
    if publication:
        reasons.append(f"{host} is a publication that reports on other organisations' work")
        return SourceQuality(url=url, tier=TRADE, score=0.7, reasons=tuple(reasons))

    if (attribution >= 3 and (schema & set(RESEARCH_SCHEMA) or has_author or has_date)
            and chrome <= 0.35 and density <= 1.5):
        reasons.append(f"names the organisation behind its figures ({attribution} attributions)")
        if has_author or has_date:
            reasons.append("carries an author or publication date")
        return SourceQuality(url=url, tier=TRADE, score=0.65, reasons=tuple(reasons))

    if attribution >= 3:
        reasons.append(f"quotes other organisations' figures ({attribution} attributions) on a page that also "
                       f"promotes its own product")
        return SourceQuality(url=url, tier=AGGREGATOR, score=0.4, reasons=tuple(reasons))

    if schema & set(RESEARCH_SCHEMA):
        reasons.append("structured as an article, but the figures are not attributed inline")
        return SourceQuality(url=url, tier=AGGREGATOR, score=0.45, reasons=tuple(reasons))

    reasons.append("restates figures without naming the organisation that produced them")
    return SourceQuality(url=url, tier=AGGREGATOR, score=0.4, reasons=tuple(reasons))
