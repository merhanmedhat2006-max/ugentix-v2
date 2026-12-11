"""Performance Monitor: collects page measurements during the run and turns them into Performance Metrics (2.6)."""
from statistics import mean


class PerformanceMonitor:
    def __init__(self):
        self.pages: list[dict] = []     # {url, load_ms, ttfb_ms, fcp_ms}
        self.requests = 0
        self.failed_requests = 0
        self.transfer_bytes = 0

    def record_page(self, url: str, load_ms, ttfb_ms=None, fcp_ms=None) -> None:
        if load_ms is not None:
            self.pages.append({"url": url, "load_ms": load_ms, "ttfb_ms": ttfb_ms, "fcp_ms": fcp_ms})

    def slowest(self):
        return max(self.pages, key=lambda p: p["load_ms"], default=None)

    def metrics(self, steps) -> list[tuple[str, float, str]]:
        out: list[tuple[str, float, str]] = []
        loads = [p["load_ms"] for p in self.pages]
        ttfbs = [p["ttfb_ms"] for p in self.pages if p["ttfb_ms"] is not None]
        fcps = [p["fcp_ms"] for p in self.pages if p["fcp_ms"] is not None]
        if loads:
            out += [("page_load_time", round(mean(loads), 1), "ms"), ("max_page_load_time", round(max(loads), 1), "ms")]
        if ttfbs:
            out.append(("time_to_first_byte", round(mean(ttfbs), 1), "ms"))
        if fcps:
            out.append(("first_contentful_paint", round(mean(fcps), 1), "ms"))
        total = len(steps)
        ok = sum(1 for s in steps if s.ok)
        out += [("pages_measured", float(len(self.pages)), "count"),
                ("total_actions", float(total), "count"),
                ("success_rate", round(100 * ok / total, 1) if total else 0.0, "percent"),
                ("network_requests", float(self.requests), "count"),
                ("failed_requests", float(self.failed_requests), "count"),
                ("transferred_size", round(self.transfer_bytes / 1024, 1), "KB")]
        return out
