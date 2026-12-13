# Design-time analysis scripts (not part of the agent)

These scripts were used before and during the build to study the dataset and check design choices:
- whether greedy allocation matches an exact optimizer (`compare_optimizer.py`, `check_greedy_samples.py`);
- which evidence gaps change plans (`investigation_triggers.py`);
- how a run's wording compares with the worked samples (`review_wording.py`, `compare_sample_run.py`).

They have their own simplified evidence code (`evidence.py`), and `investigation_triggers.py` reads question
text with simple regular expressions for measurement only.

The agent does not import any of them: it lives in `code/agent/`, and there the LLM reads the requests and
the data's free-text fields (see the main README). Keep them for reference or delete the folder; nothing
in `code/main.py`, `code/agent/` or `code/evaluation/` depends on it.
