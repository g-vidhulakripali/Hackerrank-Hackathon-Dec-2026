"""Unit tests (no network): cutoff filtering, snapshot choice, ad caps, the optimizer, constraint
validation, tool-argument validation and the answer check."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.allocator import allocate, exact, gate, greedy, objective  # noqa: E402
from agent.analyst import Toolbox, ToolCall, check_answer  # noqa: E402
from agent.evidence import CaseEvidence, Cell, build, resolve_ad_cap, select_outcome, visible  # noqa: E402
from agent.language import Composition  # noqa: E402
from agent.semantics import TextLabels  # noqa: E402
from agent.spec import Exclusion, MinOutcomes, PlanConstraints, RequestSpec, SharedCap, SharedCapStated, number_in, \
    quoted, validate_constraints  # noqa: E402
from fakes import composition, store_and_requests  # noqa: E402


def cell(ad, scope, spend, outcomes, cap=100.0, ad_cap=None, rate=(1, 100), eligible=1, status="confirmed"):
    c = Cell(ad=ad, scope=scope, region=scope.upper(), eligible=eligible, scope_cap=cap, ad_source="campaign",
             spend=spend, outcomes=outcomes, outcome_status=status, sec_num=rate[0], sec_den=rate[1],
             sec_status="confirmed", ad_cap=ad_cap)
    c.meets_limit = 100.0 * rate[0] / rate[1] <= 10
    return c


def evidence(cells, budget=150, objective="cost_per_outcome", question="Fund the best option."):
    req = {"case_id": "case_x", "campaign_id": "c", "question": question, "as_of": "2026-06-01",
           "decision_deadline": "2026-06-05", "budget_usd": str(budget), "objective": objective,
           "outcome_value_usd": "", "incentive_cost_usd": "", "secondary_metric": "m",
           "secondary_operator": "<=", "secondary_limit_pct": "10"}
    return CaseEvidence(req=req, cells=cells, scopes=[{"scope_id": c.scope, "region": c.region} for c in cells],
                        ab_tests={}, segments={}, peer_ads=[], funnel={})


class CutoffTests(unittest.TestCase):
    def test_reports_after_the_cutoff_are_invisible(self):
        rows = [{"reported_on": "2026-05-01"}, {"reported_on": "2026-06-01"}, {"reported_on": "2026-06-02"}]
        self.assertEqual(len(visible(rows, "2026-06-01")), 2)

    def test_snapshot_choice_prefers_trust_then_date(self):
        labels = TextLabels({"final": {"label": "authoritative"}, "dash": {"label": "unreliable"},
                             "plain": {"label": "standard"}}, {})
        rows = [{"report_id": "a", "reported_on": "2026-05-01", "measurement_definition": "final"},
                {"report_id": "b", "reported_on": "2026-05-20", "measurement_definition": "dash"},
                {"report_id": "c", "reported_on": "2026-05-10", "measurement_definition": "plain"},
                {"report_id": "d", "reported_on": "2026-07-01", "measurement_definition": "final"}]
        chosen, superseded = select_outcome(rows, "2026-06-01", labels)
        self.assertEqual(chosen["report_id"], "a")          # authoritative beats newer ones; d is after the cutoff
        self.assertEqual({r["report_id"] for r in superseded}, {"b", "c"})

    def test_unlabelled_text_is_an_error_not_a_guess(self):
        with self.assertRaises(KeyError):
            TextLabels({}, {}).authority("never classified")

    def test_ad_cap_applies_only_once_effective(self):
        class S:
            limits_by = {("s1", "ad_1"): [
                {"limit_id": "old", "reported_on": "2026-05-01", "effective_on": "2026-05-01", "max_spend_usd": 80},
                {"limit_id": "next", "reported_on": "2026-05-20", "effective_on": "2026-06-10", "max_spend_usd": 20}]}
        self.assertEqual(resolve_ad_cap(S, "s1", "ad_1", "2026-06-01")["limit_id"], "old")
        self.assertEqual(resolve_ad_cap(S, "s1", "ad_1", "2026-06-15")["limit_id"], "next")

    def test_real_case_uses_only_evidence_reported_by_the_cutoff(self):
        store, reqs = store_and_requests()
        req = reqs["case_150"]
        ev = build(store, req)
        reported = {r["report_id"]: r["reported_on"] for r in store.outcomes + store.secondary}
        for c in ev.cells:
            for rid in c.outcome_reports + c.secondary_reports:
                self.assertLessEqual(reported[rid], req["as_of"])
            for did in c.deliveries:
                self.assertLessEqual(store.delivery_by_id[did]["delivery_date"], req["as_of"])


class OptimizerTests(unittest.TestCase):
    def test_greedy_fills_best_value_per_dollar_within_caps(self):
        ev = evidence([cell("a", "s1", 100, 20, cap=60), cell("b", "s2", 100, 10, cap=200)], budget=150)
        plan, left, _ = allocate(ev, RequestSpec())
        self.assertEqual([(f.cell.ad, f.usd) for f in plan], [("a", 60.0), ("b", 90.0)])
        self.assertEqual(left, 0)

    def test_mandatory_gates_cannot_be_bypassed(self):
        bad = [cell("x", "s1", 10, 50, rate=(30, 100)), cell("y", "s2", 10, 50, eligible=0),
               cell("z", "s3", 10, None, status="pending")]
        self.assertEqual(allocate(evidence(bad), RequestSpec())[0], [])
        self.assertEqual(gate(bad[0], RequestSpec()), "fails secondary limit")
        self.assertEqual(gate(bad[2], RequestSpec()), "primary outcome pending")

    def test_constraints_exclude_and_require_minimums(self):
        cells = [cell("a", "s1", 100, 20), cell("b", "s2", 100, 15), cell("b", "s3", 100, 5)]
        spec = RequestSpec(excluded=[("a", None)], min_outcomes=10)
        plan, left, _ = allocate(evidence(cells), spec)
        self.assertEqual([(f.cell.ad, f.cell.scope) for f in plan], [("b", "s2")])

    def test_shared_cap_is_respected_and_exact_certifies_greedy(self):
        rng = random.Random(7)
        for _ in range(60):
            cells = [cell(f"ad{i}", f"s{i % 3}", rng.uniform(20, 200), rng.randint(1, 60), cap=rng.uniform(20, 120),
                          ad_cap=rng.choice([None, rng.uniform(5, 80)])) for i in range(6)]
            ev = evidence(cells, budget=rng.uniform(50, 300))
            spec = RequestSpec(shared_caps=[SharedCap(ads=["ad0", "ad1"], cap_usd=rng.uniform(10, 60))])
            g, _ = greedy(ev, spec)
            e, _ = exact(ev, spec)
            plan, left, cert = allocate(ev, spec)
            # Both plans are rounded to cents, so allow one cent per option times its value per dollar.
            slack = 0.01 * sum(f.vpd for f in e + g)
            self.assertGreaterEqual(objective(e) + slack, objective(g))
            self.assertAlmostEqual(cert["exact_objective"], objective(e), places=4)
            self.assertLessEqual(sum(f.usd for f in plan if f.cell.ad in ("ad0", "ad1")),
                                 spec.shared_caps[0].cap_usd + 0.01)
            self.assertLessEqual(sum(f.usd for f in plan), float(ev.req["budget_usd"]) + 0.01)


class ConstraintValidationTests(unittest.TestCase):
    Q = "Fund the best option. The client will only back placements with no fewer than 100 settled orders; " \
        "nothing may go to the Northeast this cycle, and ad_a and ad_b share a $60 cap."

    def ev(self):
        return evidence([cell("ad_a", "s1", 100, 120), cell("ad_b", "s2", 100, 90)], question=self.Q)

    def test_quote_and_number_matching(self):
        self.assertTrue(quoted("No fewer than 100  settled orders", self.Q))
        self.assertFalse(quoted("at least 100 settled orders", self.Q))
        self.assertTrue(number_in(100, "no fewer than 100 settled"))
        self.assertFalse(number_in(10, "no fewer than 100 settled"))
        self.assertFalse(number_in(5, "in 2025 we paid $15"))

    def test_grounded_constraints_are_accepted(self):
        pc = PlanConstraints(min_outcomes=MinOutcomes(value=100, quote="no fewer than 100 settled orders"),
                             shared_caps=[SharedCapStated(ads=["ad_a", "ad_b"], cap_usd=60,
                                                          quote="ad_a and ad_b share a $60 cap")],
                             exclusions=[Exclusion(ad="ad_b", scope="s2", basis="client_instruction",
                                                   quote="nothing may go to the Northeast this cycle", reason="r")])
        spec, accepted, rejected = validate_constraints(pc, None, self.ev())
        self.assertEqual(rejected, [])
        self.assertEqual(spec.min_outcomes, 100)
        self.assertEqual(spec.excluded, [("ad_b", "s2")])
        self.assertEqual(len(accepted), 3)

    def test_unsupported_constraints_are_rejected(self):
        pc = PlanConstraints(min_outcomes=MinOutcomes(value=150, quote="no fewer than 100 settled orders"),
                             exclusions=[Exclusion(ad="ad_a", basis="client_instruction", quote="the client hates ad_a",
                                                   reason="r"),
                                         Exclusion(ad="ad_zzz", basis="client_instruction", quote="nothing may go", reason="r")])
        spec, accepted, rejected = validate_constraints(pc, None, self.ev())
        self.assertEqual(accepted, [])
        self.assertEqual(len(rejected), 3)
        self.assertEqual(spec, RequestSpec())

    def test_evidence_exclusion_must_cite_a_record_of_that_option(self):
        store, reqs = store_and_requests()
        ev = build(store, reqs["case_150"])
        other = next(c for c in ev.cells if c.ad != "ad_50")
        good = PlanConstraints(exclusions=[Exclusion(ad="ad_50", scope="scope_723", basis="evidence",
                                                     source_id=next(c for c in ev.cells if c.ad == "ad_50").outcome_reports[0],
                                                     reason="r")])
        bad = PlanConstraints(exclusions=[Exclusion(ad="ad_50", scope="scope_723", basis="evidence",
                                                    source_id=other.outcome_reports[0], reason="r")])
        self.assertEqual(validate_constraints(good, store, ev)[2], [])
        self.assertEqual(len(validate_constraints(bad, store, ev)[2]), 1)


class ToolAndAnswerTests(unittest.TestCase):
    def setUp(self):
        self.store, reqs = store_and_requests()
        self.ev = build(self.store, reqs["case_150"])
        self.tools = Toolbox(self.store, None, self.ev)

    def test_malformed_tool_arguments_are_reported_not_ignored(self):
        res = self.tools.run(ToolCall(name="get_report_history", args={"ad": "ad_50", "use_plan": "x"}))
        self.assertIn("invalid arguments", res["error"])
        self.assertTrue(any("use_plan" in p for p in res["problems"]))
        res = self.tools.run(ToolCall(name="get_ad_limits", args={"scope": "scope_723"}))
        self.assertTrue(any(p.startswith("ad") for p in res["problems"]))
        self.assertEqual(self.tools.run(ToolCall(name="allocate", args={}))["error"], "unknown tool 'allocate'")
        self.assertEqual(self.tools.arg_errors, 3)

    def test_valid_tool_call_runs(self):
        res = self.tools.run(ToolCall(name="get_report_history", args={"ad": "ad_50", "scope": "scope_723"}))
        self.assertIn("snapshots", res["scope_723"])
        every = self.tools.run(ToolCall(name="get_report_history", args={"ad": "ad_51"}))
        self.assertEqual(sorted(every), sorted(c.scope for c in self.ev.cells if c.ad == "ad_51"))
        self.assertIn("options", self.tools.run(ToolCall(name="get_ad_limits", args={"ad": "ad_999"})))

    def test_metric_named_with_underscores_counts(self):
        plan, _, _ = allocate(self.ev, RequestSpec())
        funded = [(f.cell.ad, f.cell.scope) for f in plan]
        rule = "Pick the arm with the lower cost_per_outcome while the rate stays <= 8%."
        if self.ev.req["objective"] == "net_value":
            rule = "Pick the arm with the higher net_value while the rate stays <= 8%."
        rule = rule.replace("8", f"{self.ev.limit:g}")
        final = Composition.model_validate(composition(funded, proposed=[
            {"arms": ["a", "b"], "varied": ["x"], "held_fixed": ["y"], "decision_rule": rule}]))
        self.assertEqual(check_answer(final, plan, self.store, self.ev), [])

    def test_answer_check_catches_plan_mismatch_and_contract_gaps(self):
        plan, _, _ = allocate(self.ev, RequestSpec())
        ok = Composition.model_validate(composition([(f.cell.ad, f.cell.scope) for f in plan]))
        self.assertEqual(check_answer(ok, plan, self.store, self.ev), [])
        wrong = Composition.model_validate(composition([("ad_51", "scope_724")], proposed=[
            {"arms": ["a", "b"], "varied": ["x"], "held_fixed": ["y"], "decision_rule": "switch if it is better"}],
            creative=[{"ad_variant_id": "ad_50", "element": "e", "reference": "r", "proposed_change": "p",
                       "reason": "r", "source_id": "creative_observations"}]))
        problems = check_answer(wrong, plan, self.store, self.ev)
        self.assertTrue(any("funded_options does not match" in p for p in problems))
        self.assertTrue(any("primary metric" in p for p in problems))
        self.assertTrue(any("secondary limit" in p for p in problems))
        self.assertTrue(any("not a record of this case" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
