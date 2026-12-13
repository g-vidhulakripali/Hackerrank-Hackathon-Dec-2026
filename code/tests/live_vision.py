"""Live check of the vision path (real API calls, free tiers): one image ad, one video window and one
whole video are sent to the vision route and the descriptions are saved with the model that answered.

Run: .venv/Scripts/python code/tests/live_vision.py [--out code/demo/live_vision.json]
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.data import DATASET_DIR, Store  # noqa: E402
from agent.language import observe  # noqa: E402
from agent.llm import LLMClient  # noqa: E402

CASES = [("image", "media/att/bring-your-phone-still-1448495016928983.jpg", None, None),
         ("video window 2-4 s", "media/barnes-and-noble/calico-critters-cozy-cottage-1540755104503237.mp4", 2000, 4000),
         ("whole video", "media/barnes-and-noble/calico-critters-cozy-cottage-1540755104503237.mp4", None, None)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("code/demo/live_vision.json"))
    args = ap.parse_args()
    store = Store()
    trace = args.out.with_suffix(".calls.jsonl")
    trace.unlink(missing_ok=True)
    llm = LLMClient(mode="live", trace_path=trace)
    results = []
    for name, path, start, end in CASES:
        ad = next(a for a in store.ads.values() if a["media_path"] == path)
        t = time.time()
        obs = observe(llm, path, "live_vision", start, end)
        call = [json.loads(line) for line in open(trace, encoding="utf-8")][-1]
        results.append({"what": name, "ad": ad["ad_id"], "media": path, "ad_copy_in_dataset": ad["ad_copy"],
                        "model": call.get("model_ref"), "latency_s": round(time.time() - t, 1),
                        "input_tokens": call.get("input_tokens"), "output_tokens": call.get("output_tokens"),
                        "observation": obs.model_dump()})
        print(f"{name}: {call.get('model_ref')} -> {obs.visual_description[:120]}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
