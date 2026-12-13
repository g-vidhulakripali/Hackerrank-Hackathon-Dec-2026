# Evaluation

Run evaluated: `output_run3.csv`, traces `trace_20261213T043833`

## Contract checks

- Header matches the output contract: yes
- Rows: 1; scored requests: 1; missing case_ids: none; unexpected case_ids: none

## Summary

- PASS: 1  WARN: 0  FAIL: 0

## Agent behaviour (from traces)

- Analyst rounds per case: {2: 1}
- Cases where the analyst replaced the baseline plan: 0
- Cases using each tool: get_ab_test 1, get_report_history 1

## Verdicts

| case_id | verdict | evidence | reasoning | decision | steps |
|---|---|---|---|---|---|
| case_201 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 14.421839, exact 14.421839, used greedy; analyst rounds 2, tool calls 3: get_report_history, get_report_history, get_ab_test; analyst's constraints changed the plan from [['ad_41', 'scope_760', 80.0], ['ad_42', 'scope_761', 35.0]] to [['ad_41', 'scope_760', 80.0]]; constraint exclusion: {"ad": "ad_42", "scope": "scope_761", "basis": "evidence", "quote": "", "source_id": "outcome-report_3109", "reason": "ad_42 in Texas (scope_761) has only 80 confirmed outcomes, below the 100-order minimum.", "verified":; constraint min_outcomes: {"value": 100, "quote": "The client will only back a placement whose delivery already shows no fewer than 100 settled Fold8 switcher orders.", "verified": "verbatim"}; answer corrected 1 time(s) after Python's check |
