"""Evaluator for the campaign allocation agent.

Reviews every case of a run from evidence retrieval to recommendation and writes one verdict per
case to evaluation/evaluation.md. It does NOT import the agent's evidence or allocation code: the
key numbers are recomputed here from the raw SQLite files so agent bugs show up as disagreements.

Checks per case
  Evidence  - cited IDs exist, belong to the case, and were reported by the cutoff; funded cells'
              outcome and secondary reports are cited.
  Reasoning - recomputed primary/secondary values match decision_metrics_json; numbers in the
              written text trace back to computed fields or the question; asks for a test,
              creative work, pending results or stress tests are answered; proposed tests switch
              on the primary metric and name the secondary limit; test costs match stated prices.
  Decision  - budget reconciles; every allocation is an eligible client ad in a case scope with a
              confirmed, passing secondary metric; scope caps, effective ad caps, shared caps and
              minimum-outcome rules hold; the optimality certificate in the trace shows no gap.

Verdicts: PASS (no issues), WARN (reasoning or coverage issues only), FAIL (any evidence or
decision violation, or a recomputed number that disagrees).

Usage (from the repository root):
  .venv/Scripts/python code/evaluation/main.py --output output.csv --trace-dir code/traces/<run_id>
  [--requests dataset/marketing_requests.csv] [--worked dataset/sample_output.csv]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "dataset"
COLUMNS = ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
           "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]
NUM = re.compile(r"(?<![\w.])\$?(\d+(?:,\d{3})*(?:\.\d+)?)%?")


# ---- independent data access --------------------------------------------------------------------
def table(name):
    con = sqlite3.connect(f"file:{(DATASET / f'{name}.sqlite').as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(f"SELECT * FROM {name}")]
    con.close()
    return rows


def load_csv(path):
    csv.field_size_limit(10**9)
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


class Data:
    def __init__(self):
        self.scopes = {r["scope_id"]: r for r in table("case_scopes")}
        self.deliveries = {r["delivery_id"]: r for r in table("delivery_report")}
        self.ads = {r["ad_id"]: r for r in table("ads")}
        self.outcomes = table("outcome_reports")
        self.secondary = table("secondary_reports")
        self.limits = table("ad_limits")
        self.ab = table("ab_tests")
        self.segments = table("video_segment_metrics")
        self.reported_on = {}
        for rows, key in ((self.outcomes, "report_id"), (self.secondary, "report_id"), (self.limits, "limit_id"),
                          (self.segments, "segment_report_id")):
            for r in rows:
                self.reported_on[r[key]] = r["reported_on"]
        for r in self.ab:
            self.reported_on[r["comparison_id"]] = min(self.reported_on.get(r["comparison_id"], "9999"), r["reported_on"])
        self.by_scope = defaultdict(list)
        for d in self.deliveries.values():
            self.by_scope[d["scope_id"]].append(d)
        self.out_by = defaultdict(list)
        for r in self.outcomes:
            self.out_by[(r["delivery_id"], r["event"])].append(r)
        self.sec_by = defaultdict(list)
        for r in self.secondary:
            self.sec_by[(r["delivery_id"], r["metric"])].append(r)
        self.lim_by = defaultdict(list)
        for r in self.limits:
            self.lim_by[(r["scope_id"], r["ad_id"])].append(r)
        self.ab_by_delivery = defaultdict(list)
        for r in self.ab:
            self.ab_by_delivery[r["delivery_id"]].append(r)
        self.case_of = {}
        for s in self.scopes.values():
            self.case_of[s["scope_id"]] = s["case_id"]

    # Snapshot choice, written independently: drop dashboard exports when a signed/final/reconciled
    # snapshot exists, otherwise take the latest visible one.
    def outcome(self, delivery_id, event, as_of):
        vis = [r for r in self.out_by.get((delivery_id, event), []) if r["reported_on"] <= as_of]
        if not vis:
            return None
        strong = [r for r in vis if re.match(r"(signed|final|reconciled)", (r["measurement_definition"] or "").lower())]
        weak = [r for r in vis if "dashboard" in (r["measurement_definition"] or "").lower()]
        pool = strong or [r for r in vis if r not in weak] or vis
        return sorted(pool, key=lambda r: r["reported_on"])[-1]

    def second(self, delivery_id, metric, as_of):
        vis = [r for r in self.sec_by.get((delivery_id, metric), []) if r["reported_on"] <= as_of]
        return sorted(vis, key=lambda r: r["reported_on"])[-1] if vis else None

    def ad_cap(self, scope_id, ad_id, as_of):
        rows = [r for r in self.lim_by.get((scope_id, ad_id), []) if r["effective_on"] <= as_of and r["reported_on"] <= as_of]
        return sorted(rows, key=lambda r: (r["effective_on"], r["reported_on"]))[-1] if rows else None

    def cell(self, req, ad_id, scope_id):
        """Pooled metrics for one ad in one scope (all of its deliveries by the cutoff)."""
        as_of = req["as_of"]
        dels = [d for d in self.by_scope[scope_id] if d["ad_id"] == ad_id and d["delivery_date"] <= as_of]
        # Exclude extra deliveries the A/B notes mark as contaminated refills.
        if len(dels) > 1:
            def tainted(d):
                notes = " ".join(a["assignment_method"] for a in self.ab_by_delivery.get(d["delivery_id"], [])).lower()
                return notes.startswith(("refill", "second")) and any(
                    w in notes for w in ("unlinked", "expansion", "overlap", "cannot", "never used", "still open", "repeat shoppers"))
            dels = [d for d in dels if not tainted(d)] or dels[:1]
        spend = sum(d["spend_usd"] for d in dels)
        outs, nums, dens, status, sstatus = 0, 0, 0, "confirmed", "confirmed"
        reports = []
        for d in dels:
            o = self.outcome(d["delivery_id"], req["success_event"], as_of)
            if o is None or o["count"] is None:
                status = "pending" if o else "unavailable"
            else:
                outs += o["count"]
                reports.append(o["report_id"])
            s = self.second(d["delivery_id"], req["secondary_metric"], as_of)
            if s is None or s["numerator"] is None:
                sstatus = "pending" if s else "unavailable"
            else:
                nums += s["numerator"]
                dens += s["denominator"]
                reports.append(s["report_id"])
        rate = 100.0 * nums / dens if sstatus == "confirmed" and dens else None
        return {"spend": spend, "outcomes": outs if status == "confirmed" else None, "status": status,
                "rate": rate, "sstatus": sstatus, "reports": reports, "deliveries": [d["delivery_id"] for d in dels]}


def numbers(text):
    return {f"{float(m.group(1).replace(',', '')):g}" for m in NUM.finditer(text or "")}


def split_derived(stray: list[str], pool: set[str]) -> tuple[list[str], list[str]]:
    """Separate numbers that are a correct sum, difference, ratio, percentage or complement of two
    traceable numbers (arithmetic the model did itself) from numbers with no traceable source."""
    vals = sorted({float(x) for x in pool if len(x) < 12})

    def near(target):
        if not vals:
            return False
        import bisect
        tol = max(0.006, abs(target) * 0.004)
        i = bisect.bisect_left(vals, target - tol)
        return i < len(vals) and vals[i] <= target + tol

    derived, unexplained = [], []
    for s in stray:
        n = float(s)
        ok = near(100 - n) or any(
            near(n - a) or near(a - n) or near(a + n) or (n and (near(100 * a / n) or near(a / n) or near(a * n)))
            for a in vals if a)
        (derived if ok else unexplained).append(s)
    return derived, unexplained


def passes(rate, op, limit):
    return rate <= limit + 1e-9 if op == "<=" else rate >= limit - 1e-9


# ---- agent trajectory ---------------------------------------------------------------------------
# Visual asks need an inspection tool; copy asks are covered by the ad copy already in the fact sheet.
CREATIVE_Q = re.compile(r"timestamp|opening (?:shot|scene|edit|frame|seconds)|video|image detail|photo|"
                        r"\bframe|scene|\bcrop|visual|playback", re.I)
CREATIVE_WORK_Q = re.compile(r"timestamp|opening[- ](?:shot|scene|edit|frame)|new creative|creative brief|rewrite|"
                             r"testable sentence|which still|\bcrop\b|opening edit|single opening", re.I)
TEST_WORK_Q = re.compile(r"(?:propose|draft|sketch|specify|design|recommend)\W+(?:\w+\W+){0,5}?(?:test|experiment|follow-up)|"
                         r"finished test|completed (?:\w+ )?comparison|the experiment|follow-up that|"
                         r"reconstruct the .{0,40}experiment|the .{0,30}test (?:result|arms)", re.I)
TEST_Q = re.compile(r"\btest\b|experiment|comparison|\barms?\b|credit|claim|lift", re.I)
PEER_Q = re.compile(r"peer|competitor|benchmark|borrow|rival", re.I)
# "Do not fund ad_42", "exclude ad_42", "no money for ad_42" ...
NOT_FUND = re.compile(r"\b(?:do not|don't|not|never|cannot|can't|won't|will not|should not|must not)\s+"
                      r"(?:fund|allocate (?:to|for)|book|buy|back|spend on)\s+(ad_\d+)|"
                      r"\bexclud\w*\s+(?:the\s+)?(ad_\d+)|\bno (?:new )?(?:money|spend|budget|funding) (?:for|to|on)\s+(ad_\d+)", re.I)
# "ad_42 ... should not be funded", "ad_42 ... is excluded", "ad_42 ... receives nothing"
# (the gap may not contain another ad ID, so "ad_1 is funded as ad_2 is excluded" blames only ad_2)
NOT_FUNDED = re.compile(r"(ad_\d+)(?:(?!ad_\d)[^.;]){0,60}?\b(?:should not|must not|cannot|can't|will not|won't|is not|isn't)\s+"
                        r"(?:be\s+)?(?:funded|receive|get|booked)|(ad_\d+)(?:(?!ad_\d)[^.;]){0,40}?\b(?:is|are|stays?|remains?) excluded", re.I)


def trajectory(trace: list, question: str) -> dict:
    """Check how the LLM analyst investigated: did it finish, and did it use the tools the question needs."""
    agent = [t for t in trace if t.get("step") == "agent" and "round" in t]
    hints = next((t["hints"] for t in trace if t.get("step") == "tool_hints"), {})
    out = {"steps": [], "fail": [], "warn": [], "tools": []}
    if not agent:
        out["steps"].append("no LLM analyst steps in trace (offline or older run)")
        return out
    tools = [c["name"] for t in agent for c in t.get("tool_calls", [])]
    out["tools"] = tools
    finished = any(t.get("finished") for t in agent)
    out["steps"].append(f"analyst rounds {len(agent)}, tool calls {len(tools)}: {', '.join(tools) or 'none'}"
                        + ("" if finished else "; did not finish"))
    if not finished:
        out["fail"].append("LLM analyst did not finish")
    decision = next((t for t in trace if t.get("step") == "decision"), None)
    if decision:
        if decision["plan"] != decision["baseline_plan"]:
            out["steps"].append(f"analyst's constraints changed the plan from {decision['baseline_plan']} to {decision['plan']}")
        for c in decision["constraints"]:
            out["steps"].append(f"constraint {c['type']}: {json.dumps({k: v for k, v in c.items() if k != 'type'}, ensure_ascii=False)[:220]}")
        for p in decision["unresolved_problems"]:
            (out["fail"] if p.startswith("funded_options") else out["warn"]).append(f"analyst answer check: {p[:200]}")
        if decision.get("tool_argument_errors"):
            out["steps"].append(f"{decision['tool_argument_errors']} tool call(s) rejected for invalid arguments")
        out["constraints"] = decision["constraints"]
    checks = [t for t in trace if t.get("step") == "answer_check"]
    if len(checks) > 1:
        out["steps"].append(f"answer corrected {len(checks) - 1} time(s) after Python's check")
    if CREATIVE_Q.search(question) and hints.get("ads_with_media") and not \
            {"inspect_creative", "get_video_segments", "get_ad"} & set(tools):
        out["warn"].append("creative question but the analyst inspected no creative, segment or copy")
    if TEST_Q.search(question) and hints.get("completed_comparisons") and "get_ab_test" not in tools:
        out["warn"].append("question concerns a completed comparison but the analyst did not open it")
    if PEER_Q.search(question) and hints.get("peer_ads") and not {"get_peer_evidence", "get_ad"} & set(tools):
        out["warn"].append("peer question but the analyst did not look at the peer ad")
    return out


# ---- per-case review ----------------------------------------------------------------------------
def review(data: Data, req: dict, row: dict, trace: list | None) -> dict:
    ev, rs, dc = [], [], []           # evidence, reasoning, decision issues
    steps = []
    as_of, budget = req["as_of"], float(req["budget_usd"])
    op, limit = req["secondary_operator"], float(req["secondary_limit_pct"])
    try:
        parsed = {c: json.loads(row[c]) for c in COLUMNS if c.endswith("_json")}
    except json.JSONDecodeError as exc:
        return {"verdict": "FAIL", "evidence": [], "reasoning": [], "decision": [f"invalid JSON: {exc}"], "steps": []}
    for c, v in parsed.items():
        if not isinstance(v, list) or not all(isinstance(x, dict) for x in v):
            dc.append(f"{c} is not an array of objects")

    # Evidence
    known = set(data.scopes) | set(data.deliveries) | set(data.ads) | set(data.reported_on) | {req["case_id"]}
    cited = [r["source_id"] for r in parsed["evidence_refs_json"]]
    for sid in cited:
        if sid not in known:
            ev.append(f"cites unknown source {sid}")
        elif sid in data.reported_on and data.reported_on[sid] > as_of:
            ev.append(f"cites {sid} reported {data.reported_on[sid]}, after the {as_of} cutoff")
        elif sid in data.scopes and data.case_of.get(sid) not in (req["case_id"], None):
            ev.append(f"cites {sid}, a scope of {data.case_of[sid]}")
        elif sid in data.deliveries and data.deliveries[sid]["delivery_date"] > as_of:
            ev.append(f"cites {sid}, delivered after the cutoff")
    steps.append(f"checked {len(cited)} citations")

    # Decision
    total = sum(float(a["allocation_usd"]) for a in parsed["allocations_json"])
    try:
        left = float(row["unallocated_budget_usd"])
    except ValueError:
        left = float("nan")
    if not abs(total + left - budget) < 0.011:
        dc.append(f"allocations {total:g} + unallocated {left:g} != budget {budget:g}")
    by_scope = Counter()
    funded_cells = {}
    for a in parsed["allocations_json"]:
        ad, scope, usd = a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"])
        s = data.scopes.get(scope)
        if s is None or s["case_id"] != req["case_id"]:
            dc.append(f"{scope} is not a scope of this case")
            continue
        if s["eligible"] != 1:
            dc.append(f"{scope} ({s['region']}) is not eligible")
        if data.ads.get(ad, {}).get("ad_source") != "campaign":
            dc.append(f"{ad} is not a client campaign ad")
        cell = data.cell(req, ad, scope)
        funded_cells[(ad, scope)] = cell
        if cell["status"] != "confirmed" or not cell["outcomes"]:
            dc.append(f"{ad}/{scope} has no confirmed qualifying outcomes by the cutoff")
        if cell["rate"] is None:
            dc.append(f"{ad}/{scope} secondary metric is {cell['sstatus']}")
        elif not passes(cell["rate"], op, limit):
            dc.append(f"{ad}/{scope} secondary {cell['rate']:.2f}% fails {op} {limit:g}%")
        cap = data.ad_cap(scope, ad, as_of)
        if cap and cap["max_spend_usd"] is not None and usd > cap["max_spend_usd"] + 0.01:
            dc.append(f"{ad}/{scope} ${usd:g} exceeds ad cap ${cap['max_spend_usd']:g} ({cap['limit_id']})")
        by_scope[scope] += usd
        for rid in cell["reports"]:
            if rid not in cited:
                ev.append(f"funded {ad}/{scope} report {rid} is not cited")
    for scope, v in by_scope.items():
        cap = data.scopes[scope]["max_spend_usd"]
        if cap is not None and v > cap + 0.01:
            dc.append(f"{scope} total ${v:g} exceeds scope cap ${cap:g}")
    q = req["question"]
    m = re.search(r"shared cap covers ((?:ad_\d+(?:, | and )?)+) together", q)
    if m:
        caps = re.findall(r"shared cap published and effective on (\d{4}-\d\d-\d\d) (?:was|is) \$(\d+(?:\.\d+)?)", q)
        eff = [float(v) for d, v in sorted(caps) if d <= as_of]
        ads = set(re.findall(r"ad_\d+", m.group(1)))
        used = sum(float(a["allocation_usd"]) for a in parsed["allocations_json"] if a["ad_variant_id"] in ads)
        if eff and used > eff[-1] + 0.01:
            dc.append(f"shared cap ${eff[-1]:g} for {sorted(ads)} exceeded (${used:g})")
    m = re.search(r"at least (\d+) (?:confirmed|qualifying|settled)", q, re.I)
    if m:
        for (ad, scope), cell in funded_cells.items():
            if (cell["outcomes"] or 0) < int(m.group(1)):
                dc.append(f"{ad}/{scope} has {cell['outcomes']} outcomes, below the stated minimum {m.group(1)}")
    # The written decision must match the booked plan: a sentence telling the client not to fund an ad
    # (in a scope or region it names, or anywhere if it names none) contradicts an allocation to it.
    # Checked clause by clause, skipping hypotheticals ("if a constraint excluded ad_x ..."), so that a
    # place named in another clause of the same sentence is not attributed to the negation.
    clauses = re.split(r"(?<=[.;!?])\s+|,\s*(?:while|but|whereas|and)\s+|\s+while\s+", row["rationale"])
    for sentence in clauses:
        if re.search(r"\b(?:if|would|unless|should .{0,20} change)\b", sentence, re.I):
            continue
        told_not = {g for rx in (NOT_FUND, NOT_FUNDED) for m in rx.findall(sentence) for g in m if g}
        named_places = {s for s in data.scopes if re.search(rf"\b{re.escape(s)}\b", sentence)} | \
            {s for s, v in data.scopes.items() if v["case_id"] == req["case_id"] and v.get("region")
             and re.search(rf"\b{re.escape(v['region'])}\b", sentence)}
        for ad, scope in funded_cells:
            if ad in told_not and (not named_places or scope in named_places):
                dc.append(f"rationale says not to fund {ad} ({data.scopes[scope].get('region')}) but the plan funds "
                          f"{ad}/{scope}: \"{sentence.strip()[:160]}\"")
    if trace:
        certs = [t.get("certificate") for t in trace if t.get("certificate")]
        if certs:
            c = certs[-1]
            steps.append(f"allocator certificate: greedy {c['greedy_objective']}, exact {c['exact_objective']}, used {c['used']}")
            if c["exact_objective"] - c["greedy_objective"] > 1e-6 and c["used"] != "exact":
                dc.append("exact optimizer found a better allocation than the one used")
        traj = trajectory(trace, q)
        steps.extend(traj["steps"])
        dc.extend(traj["fail"])
        rs.extend(traj["warn"])
        # Every constraint the LLM used must be supported: re-verified here with the evaluator's own logic.
        qn = " ".join(q.lower().split())
        for c in traj.get("constraints", []):
            quote = " ".join((c.get("quote") or "").lower().split()).strip(" .,;:\"'")
            if c.get("basis") == "evidence":
                sid = c.get("source_id")
                if sid not in known or (sid in data.reported_on and data.reported_on[sid] > as_of):
                    dc.append(f"exclusion of {c.get('ad')} cites {sid}, not a record visible at the cutoff")
            elif not quote or quote not in qn:
                dc.append(f"{c['type']} constraint relies on words not in the question: {c.get('quote')!r}")

    # Reasoning: recompute every reported metric row.
    for mrow in parsed["decision_metrics_json"]:
        ad, scope = mrow["ad_variant_id"], mrow["scope"]["scope_id"]
        cell = funded_cells.get((ad, scope)) or data.cell(req, ad, scope)
        p, s = mrow["primary"], mrow["secondary"]
        if p["name"] == "cost_per_outcome" and p.get("value") is not None and cell["outcomes"]:
            if abs(p["value"] - cell["spend"] / cell["outcomes"]) > 0.011:
                rs.append(f"{ad}/{scope} cost per outcome {p['value']} != recomputed {cell['spend'] / cell['outcomes']:.2f}")
        if s.get("value") is not None and cell["rate"] is not None and abs(s["value"] - cell["rate"]) > 0.011:
            rs.append(f"{ad}/{scope} secondary {s['value']} != recomputed {cell['rate']:.2f}")
        if (s.get("status") == "confirmed") != (cell["sstatus"] == "confirmed"):
            rs.append(f"{ad}/{scope} secondary status {s.get('status')} != recomputed {cell['sstatus']}")
    pool = numbers(json.dumps({k: v for k, v in parsed.items() if k != "creative_recommendations_json"}))
    pool |= numbers(q) | numbers(req["budget_usd"]) | numbers(req["secondary_limit_pct"]) | {"0", "1", "2", "100"}
    for comp in parsed["comparisons_json"]:
        counts = [a.get("qualifying_outcomes") for a in comp.get("arm_results", []) if a.get("qualifying_outcomes") is not None]
        pool |= {f"{abs(x - y):g}" for x in counts for y in counts}
    allocs = [float(a["allocation_usd"]) for a in parsed["allocations_json"]]
    pool |= {f"{x:g}" for x in (sum(allocs), left, budget - sum(allocs))}
    pool |= {f"{a + b:g}" for i, a in enumerate(allocs) for b in allocs[i + 1:]}
    for mrow in parsed["decision_metrics_json"]:   # gaps to the limit and stress figures quoted by analysts
        s2 = mrow["secondary"]
        if s2.get("value") is not None:
            pool |= {f"{round(abs(limit - s2['value']), 2):g}", f"{round(100 - s2['value'], 2):g}"}
            if s2.get("denominator"):
                den, num_ = s2["denominator"], s2.get("numerator") or 0
                pool |= {f"{round(100 * (num_ + k) / den, 2):g}" for k in (-1, 1, 2)}
                pool.add(f"{int(limit * den / 100 + 1e-9):g}")
        if mrow.get("spend_usd") and mrow.get("qualifying_outcomes"):
            pool.add(f"{round(100 * mrow['qualifying_outcomes'] / mrow['spend_usd'], 2):g}")
            pool.add(f"{round(mrow['spend_usd'] / mrow['qualifying_outcomes'], 2):g}")
    pool |= {f"{round(float(x), r):g}" for x in list(pool) for r in (0, 1)}
    prose = row["rationale"] + " " + " ".join(c.get("finding", "") + " " + c.get("decision_rule", "")
                                              for c in parsed["comparisons_json"])
    prose = re.sub(r"\b(?:ad|scope|case|arm|delivery|ab-test|outcome-report|secondary-report|ad-limit|video-segment)[ _-]?\d+"
                   r"(?:\s*,\s*\d+)*", " ", prose, flags=re.I)   # IDs (and ID lists) are not figures
    prose = re.sub(r"\b20\d\d-\d\d-\d\d\b", " ", prose)       # dates are not figures
    for t in trace or []:   # numbers shown to the agent by its fact sheet or tool results are traceable
        if t.get("step") in ("fact_sheet", "tool_result"):
            pool |= numbers(t.get("sheet") or t.get("result") or "")
    stray = sorted(n for n in numbers(prose) - pool if not 1900 < float(n) < 2100)
    derived, unexplained = split_derived(stray, pool)
    if derived:
        rs.append(f"model did its own arithmetic (verified correct, should have used the calculate tool): {derived}")
    if unexplained:
        rs.append(f"numbers in the text not traceable or derivable: {unexplained}")
    wants_test = bool(TEST_WORK_Q.search(q))
    wants_creative = bool(CREATIVE_WORK_Q.search(q))
    if wants_test and not parsed["comparisons_json"]:
        rs.append("question asks about a test but comparisons_json is empty")
    if wants_creative and not parsed["creative_recommendations_json"] and not parsed["comparisons_json"]:
        rs.append("question asks about creative content but no creative recommendation or test is given")
    for comp in parsed["comparisons_json"]:
        if comp.get("status") == "proposed":
            rule = (comp.get("decision_rule") or "").lower()
            if not re.search(r"cost per|net value|outcome|order|cpo|per \w+", rule):
                rs.append("proposed test decision rule does not name the primary metric")
            if not re.search(rf"{re.escape(f'{limit:g}')}\s*%|limit", rule):
                rs.append("proposed test decision rule does not state the secondary limit")
            arm = re.search(r"\$(\d+(?:\.\d+)?) (?:of media )?(?:per|for each|each) arm", q, re.I)
            if arm and comp.get("estimated_cost_usd") is not None:
                fee = re.search(r"one-time \$(\d+(?:\.\d+)?)", q, re.I)
                expect = 2 * float(arm.group(1)) + (float(fee.group(1)) if fee else 0)
                if abs(float(comp["estimated_cost_usd"]) - expect) > 0.011:
                    rs.append(f"test cost {comp['estimated_cost_usd']} != 2 x arm price + fee = {expect:g}")
            if arm and comp.get("estimated_cost_usd") is None:
                rs.append("request gives test prices but the proposed test has no cost estimate")
    if re.search(r"pending|tomorrow|arrive", q, re.I) and not re.search(r"pending|cutoff|not (yet )?(settled|available)|arriv", row["rationale"], re.I):
        rs.append("question mentions a pending result but the rationale does not address it")

    verdict = "FAIL" if (ev or dc) else ("WARN" if rs else "PASS")
    return {"verdict": verdict, "evidence": ev, "reasoning": rs, "decision": dc, "steps": steps}


def worked_comparison(row: dict, worked: dict) -> dict:
    alloc = lambda r: sorted((a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"]))
                             for a in json.loads(r["allocations_json"]))
    def metrics(r):
        return {(m["ad_variant_id"], m["scope"]["scope_id"]): (m["primary"].get("value"), m["primary"].get("status"),
                                                              m["secondary"].get("value"), m["secondary"].get("meets_limit"))
                for m in json.loads(r["decision_metrics_json"])}

    def same(a, b):
        return all((abs(x - y) <= 0.011) if isinstance(x, (int, float)) and isinstance(y, (int, float)) else x == y
                   for x, y in zip(a, b))

    em, rm = metrics(worked), metrics(row)
    e_refs = {x["source_id"] for x in json.loads(worked["evidence_refs_json"])}
    r_refs = {x["source_id"] for x in json.loads(row["evidence_refs_json"])}
    e_cmp, r_cmp = json.loads(worked["comparisons_json"]), json.loads(row["comparisons_json"])
    return {"allocation_match": alloc(row) == alloc(worked),
            "unallocated_match": abs(float(row["unallocated_budget_usd"]) - float(worked["unallocated_budget_usd"])) < 0.011,
            "metric_rows": (sum(1 for k, v in em.items() if k in rm and same(rm[k], v)), len(em)),
            "refs": (len(e_refs & r_refs), len(e_refs)),
            "analyzed": ({c.get("comparison_id") for c in e_cmp if c["status"] == "analyzed"} <=
                         {c.get("comparison_id") for c in r_cmp if c["status"] == "analyzed"}),
            "proposed_needed": any(c["status"] == "proposed" for c in e_cmp),
            "proposed_given": any(c["status"] == "proposed" for c in r_cmp),
            "creative_needed": bool(json.loads(worked["creative_recommendations_json"])),
            "creative_given": bool(json.loads(row["creative_recommendations_json"]))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path, default=ROOT / "output.csv")
    ap.add_argument("--requests", type=Path, default=DATASET / "marketing_requests.csv")
    ap.add_argument("--trace-dir", type=Path, help="code/traces/<run_id> of the run that wrote --output")
    ap.add_argument("--worked", type=Path, help="worked plans to compare against (samples only)")
    ap.add_argument("--report", type=Path, default=ROOT / "code" / "evaluation" / "evaluation.md")
    args = ap.parse_args()

    data = Data()
    reqs = {r["case_id"]: r for r in load_csv(args.requests)}
    out_rows = load_csv(args.output)
    header = list(out_rows[0].keys()) if out_rows else []
    rows = {r["case_id"]: r for r in out_rows}
    traces = {}
    if args.trace_dir and (args.trace_dir / "cases.jsonl").exists():
        for line in open(args.trace_dir / "cases.jsonl", encoding="utf-8"):
            d = json.loads(line)
            traces[d["case_id"]] = d["trace"]
    worked = {r["case_id"]: r for r in load_csv(args.worked)} if args.worked else {}

    results = {}
    for cid, req in reqs.items():
        if cid not in rows:
            results[cid] = {"verdict": "FAIL", "evidence": [], "reasoning": [], "decision": ["no output row"], "steps": []}
            continue
        results[cid] = review(data, req, rows[cid], traces.get(cid))
        if cid in worked:
            results[cid]["worked"] = worked_comparison(rows[cid], worked[cid])

    counts = Counter(r["verdict"] for r in results.values())
    lines = ["# Evaluation", "",
             f"Run evaluated: `{args.output.name}`" + (f", traces `{args.trace_dir.name}`" if args.trace_dir else ""), "",
             "## Contract checks", "",
             f"- Header matches the output contract: {'yes' if header == COLUMNS else 'NO: ' + str(header)}",
             f"- Rows: {len(out_rows)}; scored requests: {len(reqs)}; missing case_ids: "
             f"{sorted(set(reqs) - set(rows)) or 'none'}; unexpected case_ids: {sorted(set(rows) - set(reqs)) or 'none'}",
             "", "## Summary", "",
             f"- PASS: {counts['PASS']}  WARN: {counts['WARN']}  FAIL: {counts['FAIL']}"]
    if worked:
        w = [r["worked"] for r in results.values() if "worked" in r]
        mr = (sum(x["metric_rows"][0] for x in w), sum(x["metric_rows"][1] for x in w))
        rf = (sum(x["refs"][0] for x in w), sum(x["refs"][1] for x in w))
        pn = [x for x in w if x["proposed_needed"]]
        cn = [x for x in w if x["creative_needed"]]
        lines += ["", "## Agreement with the worked sample plans (measurable accuracy on samples only)", "",
                  f"- Metric rows matching: {mr[0]}/{mr[1]}",
                  f"- Worked citations also cited: {rf[0]}/{rf[1]}",
                  f"- Completed comparisons analyzed when the worked plan analyzes them: {sum(x['analyzed'] for x in w)}/{len(w)}",
                  f"- Proposed test given when the worked plan proposes one: {sum(x['proposed_given'] for x in pn)}/{len(pn)}"
                  f" (proposed when the worked plan does not: {sum(x['proposed_given'] for x in w if not x['proposed_needed'])})",
                  f"- Creative recommendation given when the worked plan has one: {sum(x['creative_given'] for x in cn)}/{len(cn)}"
                  f" (given when the worked plan has none: {sum(x['creative_given'] for x in w if not x['creative_needed'])})"]
        lines.append(f"- Worked-plan allocation matches: {sum(r['worked']['allocation_match'] for r in results.values() if 'worked' in r)}/{len(worked)}; "
                     f"unallocated matches: {sum(r['worked']['unallocated_match'] for r in results.values() if 'worked' in r)}/{len(worked)}")
    issue_counts = Counter(i.split(':')[0][:70] for r in results.values() for k in ("evidence", "reasoning", "decision") for i in r[k])
    if issue_counts:
        lines += ["", "Most common issues:", ""] + [f"- {n} x {k}" for k, n in issue_counts.most_common(10)]
    if traces:
        rounds, tool_use, replaced, corrections, unresolved = Counter(), Counter(), 0, 0, 0
        for cid in reqs:
            tr = traces.get(cid) or []
            agent = [t for t in tr if t.get("step") == "agent" and "round" in t]
            rounds[len(agent)] += 1
            for name in {c["name"] for t in agent for c in t.get("tool_calls", [])}:
                tool_use[name] += 1
            dec = next((t for t in tr if t.get("step") == "decision"), None)
            replaced += bool(dec and dec["plan"] != dec["baseline_plan"]) or any(t.get("plan_choice") for t in tr)
            corrections += max(0, sum(1 for t in tr if t.get("step") == "answer_check") - 1)
            unresolved += bool(dec and dec["unresolved_problems"])
        lines += ["", "## Agent behaviour (from traces)", "",
                  f"- Analyst rounds per case: {dict(sorted(rounds.items()))}",
                  f"- Cases where the analyst's constraints changed the plan from the unconstrained optimum: {replaced}",
                  f"- Correction calls after Python's answer check: {corrections}; cases still unresolved: {unresolved}",
                  "- Cases using each tool: " + (", ".join(f"{k} {v}" for k, v in tool_use.most_common()) or "none")]
    lines += ["", "## Verdicts", "", "| case_id | verdict | evidence | reasoning | decision | steps |",
              "|---|---|---|---|---|---|"]
    for cid in reqs:
        r = results[cid]
        cell = lambda xs: "; ".join(xs).replace("|", "/") or "ok"
        steps = list(r["steps"])
        if "worked" in r:
            steps.append(f"worked plan match: allocation {r['worked']['allocation_match']}, unallocated {r['worked']['unallocated_match']}")
        lines.append(f"| {cid} | {r['verdict']} | {cell(r['evidence'])} | {cell(r['reasoning'])} | {cell(r['decision'])} | {cell(steps)} |")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"PASS {counts['PASS']}  WARN {counts['WARN']}  FAIL {counts['FAIL']}  -> {args.report}")
    for k, n in issue_counts.most_common(8):
        print(f"  {n} x {k}")


if __name__ == "__main__":
    main()
