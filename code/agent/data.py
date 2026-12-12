"""Read-only access to the kickoff inputs, loaded once into memory and indexed."""
from __future__ import annotations

import csv
import sqlite3
from collections import defaultdict
from functools import cached_property
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET_DIR = REPO_ROOT / "dataset"

TABLES = ("case_scopes", "delivery_report", "outcome_reports", "secondary_reports",
          "ad_limits", "ab_tests", "video_segment_metrics", "ads")


def _read_table(dataset: Path, name: str) -> list[dict]:
    uri = f"file:{(dataset / f'{name}.sqlite').as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(f"SELECT * FROM {name}")]
    finally:
        con.close()


def read_requests(path: Path) -> list[dict]:
    csv.field_size_limit(10**9)
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


class Store:
    """All tables in memory with the indexes the agent needs."""

    def __init__(self, dataset: Path = DATASET_DIR):
        self.dataset = dataset
        t = {name: _read_table(dataset, name) for name in TABLES}
        self.scopes = t["case_scopes"]
        self.deliveries = t["delivery_report"]
        self.outcomes = t["outcome_reports"]
        self.secondary = t["secondary_reports"]
        self.limits = t["ad_limits"]
        self.ab_tests = t["ab_tests"]
        self.segments = t["video_segment_metrics"]
        self.ads = {r["ad_id"]: r for r in t["ads"]}
        self._index()

    def _index(self) -> None:
        def group(rows, *keys):
            out = defaultdict(list)
            for r in rows:
                out[tuple(r[k] for k in keys) if len(keys) > 1 else r[keys[0]]].append(r)
            return out

        self.scope_by_id = {r["scope_id"]: r for r in self.scopes}
        self.scopes_by_case = group(self.scopes, "case_id")
        self.delivery_by_id = {r["delivery_id"]: r for r in self.deliveries}
        self.deliveries_by_scope = group(self.deliveries, "scope_id")
        self.deliveries_by_ad = group(self.deliveries, "ad_id")
        self.outcomes_by = group(self.outcomes, "delivery_id", "event")
        self.outcomes_by_delivery = group(self.outcomes, "delivery_id")
        self.secondary_by = group(self.secondary, "delivery_id", "metric")
        self.limits_by = group(self.limits, "scope_id", "ad_id")
        self.ab_by_delivery = group(self.ab_tests, "delivery_id")
        self.ab_by_comparison = group(self.ab_tests, "comparison_id")
        self.segments_by_delivery = group(self.segments, "delivery_id")

    @cached_property
    def briefs(self) -> dict[str, str]:
        """Campaign brief markdown keyed by campaign_id."""
        out = {}
        for path in sorted((self.dataset / "campaign_briefs").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            for line in text.splitlines():
                if "Campaign ID" in line and "`" in line:
                    out[line.split("`")[1]] = text
                    break
        return out
