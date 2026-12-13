"""End-to-end tests of run_case on real dataset cases with a scripted LLM (no network).

They check the software, not the model: that decisions the model states are executed, that the
written answer is checked against the booked plan, that loops are bounded, that failures are
explicit, and that the request CSV and the campaign data are really what drive the output.
"""
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.analyst import MAX_CORRECTIONS  # noqa: E402
from agent.data import DATASET_DIR, Store  # noqa: E402
from agent.evidence import build  # noqa: E402
from agent.pipeline import run_case, validate  # noqa: E402
from agent.router import AllQuotasExhausted  # noqa: E402
from agent.semantics import label_texts  # noqa: E402
from agent.spec import RequestSpec  # noqa: E402
from fakes import ScriptedLLM, composition, step, store_and_requests  # noqa: E402

NE = "No new money may go to the Northeast market this cycle."


def modified_150(reqs):
    req = dict(reqs["case_150"])
    req["question"] += " " + NE
    return req


def northeast_exclusions():
    return {"exclusions": [{"ad": "ad_50", "scope": "scope_723", "basis": "client_instruction",
                            "quote": "No new money may go to the Northeast market", "reason": "client rule"},
                           {"ad": "ad_51", "scope": "scope_723", "basis": "client_instruction",
                            "quote": "No new money may go to the Northeast market", "reason": "client rule"}]}


def booked(row):
    return sorted((a["ad_variant_id"], a["scope"]["scope_id"]) for a in row["allocations_json"])


class DecisionExecutionTests(unittest.TestCase):
    def setUp(self):
        self.store, self.reqs = store_and_requests()

    def test_stated_exclusion_is_executed_and_answer_matches(self):
        llm = ScriptedLLM({"agent": [
            step("client rules out the Northeast", constraints=northeast_exclusions(),
                 tools=[{"name": "get_brief", "args": {}}]),
            step("done", final=composition([("ad_51", "scope_724")], "Fund ad_51 in the Midwest only."))]})
        row, trace = run_case(self.store, llm, modified_150(self.reqs))
        self.assertEqual(booked(row), [("ad_51", "scope_724")])
        self.assertEqual(row["unallocated_budget_usd"], 90)
        decision = next(t for t in trace if t["step"] == "decision")
        self.assertEqual(decision["unresolved_problems"], [])
        self.assertEqual(len(decision["constraints"]), 2)
        self.assertEqual(next(t for t in trace if t["step"] == "validate")["problems"], [])

    def test_constraints_stated_in_the_final_step_are_executed_then_checked(self):
        # The model decides only when finishing and lists the plan it expects; the plan follows its decision.
        llm = ScriptedLLM({"agent": [step("decide and finish", constraints=northeast_exclusions(),
                                          final=composition([("ad_51", "scope_724")]))]})
        row, trace = run_case(self.store, llm, modified_150(self.reqs))
        self.assertEqual(booked(row), [("ad_51", "scope_724")])
        self.assertEqual(llm.count("agent_correct"), 0)

    def test_mismatch_is_fed_back_and_corrected(self):
        llm = ScriptedLLM({
            "agent": [step("finish", constraints=northeast_exclusions(),
                           final=composition([("ad_50", "scope_723"), ("ad_51", "scope_724")]))],
            "agent_correct": [{"plan_constraints": None, "final": composition([("ad_51", "scope_724")])}]})
        row, trace = run_case(self.store, llm, modified_150(self.reqs))
        self.assertEqual(llm.count("agent_correct"), 1)
        feedback = llm.calls[-1][1][-1]
        self.assertIn("funded_options does not match the booked plan", feedback)
        self.assertEqual(next(t for t in trace if t["step"] == "decision")["unresolved_problems"], [])

    def test_persistent_mismatch_is_bounded_and_reported(self):
        wrong = {"plan_constraints": None, "final": composition([("ad_50", "scope_723")])}
        llm = ScriptedLLM({"agent": [step("finish", constraints=northeast_exclusions(),
                                          final=composition([("ad_50", "scope_723")]))],
                           "agent_correct": [wrong] * 5})
        row, trace = run_case(self.store, llm, modified_150(self.reqs))
        self.assertEqual(llm.count("agent_correct"), MAX_CORRECTIONS)
        problems = next(t for t in trace if t["step"] == "validate")["problems"]
        self.assertTrue(any(p.startswith("analyst: funded_options") for p in problems))
        self.assertEqual(booked(row), [("ad_51", "scope_724")])   # the verified decision is still what is booked

    def test_unsupported_exclusion_cannot_change_the_plan(self):
        made_up = {"exclusions": [{"ad": "ad_50", "scope": "scope_723", "basis": "client_instruction",
                                   "quote": "the client dislikes the Northeast", "reason": "invented"}]}
        llm = ScriptedLLM({"agent": [step("exclude", constraints=made_up),
                                     step("finish", final=composition([("ad_50", "scope_723"), ("ad_51", "scope_724")]))]})
        row, trace = run_case(self.store, llm, dict(self.reqs["case_150"]))
        self.assertEqual(booked(row), [("ad_50", "scope_723"), ("ad_51", "scope_724")])
        rejected = next(t for t in trace if t["step"] == "constraints")["rejected"]
        self.assertTrue(rejected and "not verbatim" in rejected[0])
        self.assertIn("rejected", llm.calls[1][1][2])   # the rejection is shown to the model next round

    def test_conflicting_constraints_leave_budget_unallocated(self):
        req = dict(self.reqs["case_201"])
        req["question"] += " Only back placements with no fewer than 5000 settled orders."
        llm = ScriptedLLM({"agent": [step("min", constraints={"min_outcomes": {
            "value": 5000, "quote": "no fewer than 5000 settled orders"}}), step("finish", final=composition([]))]})
        row, _ = run_case(self.store, llm, req)
        self.assertEqual(row["allocations_json"], [])
        self.assertEqual(row["unallocated_budget_usd"], float(req["budget_usd"]))

    def test_malformed_tool_arguments_get_feedback_and_the_loop_is_bounded(self):
        bad = [{"name": "get_ad_limits", "args": {"args": {"ad": "ad_50"}}}]
        llm = ScriptedLLM({"agent": [step("x", tools=bad)] * 3,
                           "agent_finish": [{"plan_constraints": None,
                                             "final": composition([("ad_50", "scope_723"), ("ad_51", "scope_724")])}]})
        row, trace = run_case(self.store, llm, dict(self.reqs["case_150"]))
        self.assertEqual(llm.count("agent"), 3)
        self.assertEqual(llm.count("agent_finish"), 1)
        results = [t for t in trace if t["step"] == "tool_result"]
        self.assertTrue(all("invalid arguments" in t["result"] for t in results))
        self.assertEqual(next(t for t in trace if t["step"] == "decision")["tool_argument_errors"], 3)

    def test_provider_failure_is_an_explicit_error(self):
        llm = ScriptedLLM({"agent": [AllQuotasExhausted("no free-tier model left today")]})
        with self.assertRaises(AllQuotasExhausted):
            run_case(self.store, llm, dict(self.reqs["case_150"]))

    def test_pending_results_are_never_funded(self):
        req = dict(self.reqs["case_58"])
        llm = ScriptedLLM({"agent": [step("finish", final=composition([]))],
                           "agent_correct": [{"plan_constraints": None, "final": composition([])}] * 2})
        row, trace = run_case(self.store, llm, req)
        self.assertNotIn(("ad_184", "scope_241"), booked(row))
        sheet = json.loads(next(t for t in trace if t["step"] == "fact_sheet")["sheet"])
        pending = next(c for c in sheet["candidates"] if c["ad"] == "ad_184" and c["scope"] == "scope_241")
        self.assertIn("pending", pending["blocked_because"])


class InputConsumptionTests(unittest.TestCase):
    def test_request_csv_values_drive_the_output(self):
        store, reqs = store_and_requests()
        req = dict(reqs["case_150"])
        req["budget_usd"] = "60"
        plan = [("ad_50", "scope_723")]
        llm = ScriptedLLM({"agent": [step("finish", final=composition(plan))]})
        row, _ = run_case(store, llm, req)
        self.assertEqual(sum(a["allocation_usd"] for a in row["allocations_json"]) + row["unallocated_budget_usd"], 60)

    def test_modified_campaign_data_changes_the_plan(self):
        store, reqs = store_and_requests()
        req = reqs["case_150"]
        before = [(f.cell.ad, f.cell.scope) for f in __import__("agent.allocator", fromlist=["x"]).allocate(build(store, req), RequestSpec())[0]]
        with tempfile.TemporaryDirectory() as tmp:
            for p in DATASET_DIR.glob("*.sqlite"):
                shutil.copy(p, tmp)
            shutil.copytree(DATASET_DIR / "campaign_briefs", Path(tmp) / "campaign_briefs")
            ev = build(store, req)
            cell = next(c for c in ev.cells if (c.ad, c.scope) == ("ad_50", "scope_723"))
            con = sqlite3.connect(Path(tmp) / "secondary_reports.sqlite")
            # Make ad_50's secondary metric fail the limit in the copy: it must drop out of the plan.
            con.execute("UPDATE secondary_reports SET numerator = denominator WHERE report_id IN (%s)"
                        % ",".join("?" * len(cell.secondary_reports)), cell.secondary_reports)
            con.commit()
            con.close()
            changed = Store(Path(tmp))
            llm = ScriptedLLM()
            changed.labels = label_texts(changed, llm, [req])
            from agent.allocator import allocate
            after = [(f.cell.ad, f.cell.scope) for f in allocate(build(changed, req), RequestSpec())[0]]
        self.assertIn(("ad_50", "scope_723"), before)
        self.assertNotIn(("ad_50", "scope_723"), after)

    def test_validation_flags_an_executed_plan_that_breaks_constraints(self):
        store, reqs = store_and_requests()
        req = modified_150(reqs)
        llm = ScriptedLLM({"agent": [step("finish", final=composition([("ad_50", "scope_723"), ("ad_51", "scope_724")]))]})
        row, _ = run_case(store, llm, req)
        spec = RequestSpec(excluded=[("ad_50", "scope_723")])
        self.assertTrue(any("not fundable" in p for p in validate(store, build(store, req), spec, row)))


class MediaTests(unittest.TestCase):
    def test_video_window_and_whole_video_frames_are_time_labelled(self):
        from agent.llm import MediaPart
        from agent.providers import Image
        video = DATASET_DIR / "media/barnes-and-noble/calico-critters-cozy-cottage-1540755104503237.mp4"
        window = MediaPart(video, 2.0, 4.0).api_parts()
        labels = [p for p in window if isinstance(p, str)]
        self.assertEqual(labels, ["Frame at 00:02.1", "Frame at 00:03.0", "Frame at 00:03.9"])
        self.assertEqual(sum(isinstance(p, Image) for p in window), 3)
        whole = MediaPart(video).api_parts()
        self.assertTrue(2 <= sum(isinstance(p, Image) for p in whole) <= 6)

    def test_image_is_sent_as_one_jpeg_without_a_time_label(self):
        from agent.llm import MediaPart
        parts = MediaPart(DATASET_DIR / "media/att/bring-your-phone-still-1448495016928983.jpg").api_parts()
        self.assertEqual(len(parts), 1)
        self.assertTrue(parts[0].jpeg.startswith(b"\xff\xd8"))

    def test_missing_media_is_reported_to_the_model(self):
        from agent.analyst import Toolbox, ToolCall
        store, reqs = store_and_requests()
        ev = build(store, reqs["case_150"])
        ad = next(a for a in store.ads.values() if a["campaign_id"] == ev.req["campaign_id"] and a["media_path"])
        saved = ad["media_path"]
        ad["media_path"] = "media/does-not-exist.mp4"
        try:
            res = Toolbox(store, ScriptedLLM(), ev).run(ToolCall(name="inspect_creative", args={"ad": ad["ad_id"]}))
        finally:
            ad["media_path"] = saved
        self.assertIn("not available", res["error"])


if __name__ == "__main__":
    unittest.main()
