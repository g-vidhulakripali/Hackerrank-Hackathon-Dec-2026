# Evaluation

Run evaluated: `output_run2.csv`, traces `trace_20261213T043133`

## Contract checks

- Header matches the output contract: yes
- Rows: 2; scored requests: 2; missing case_ids: none; unexpected case_ids: none

## Summary

- PASS: 2  WARN: 0  FAIL: 0

## Agent behaviour (from traces)

- Analyst rounds per case: {3: 2}
- Cases where the analyst replaced the baseline plan: 0
- Cases using each tool: get_report_history 2, get_ab_test 1, get_brief 1

## Verdicts

| case_id | verdict | evidence | reasoning | decision | steps |
|---|---|---|---|---|---|
| case_150 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 127.811502, exact 127.811502, used greedy; analyst rounds 3, tool calls 5: get_report_history, get_report_history, get_report_history, get_report_history, get_report_history; analyst's constraints changed the plan from [['ad_50', 'scope_723', 62.0], ['ad_51', 'scope_724', 35.0]] to [['ad_51', 'scope_724', 35.0]]; constraint exclusion: {"ad": "ad_50", "scope": "scope_723", "basis": "client_instruction", "quote": "New this week: the Northeast distributor contract lapsed, so no new money may go to the Northeast market this cycle.", "source_id": "", "reas; constraint exclusion: {"ad": "ad_51", "scope": "scope_723", "basis": "client_instruction", "quote": "New this week: the Northeast distributor contract lapsed, so no new money may go to the Northeast market this cycle.", "source_id": "", "reas |
| case_201 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 14.421839, exact 14.421839, used greedy; analyst rounds 3, tool calls 6: get_brief, get_report_history, get_report_history, get_report_history, get_report_history, get_ab_test; analyst's constraints changed the plan from [['ad_41', 'scope_760', 80.0], ['ad_42', 'scope_761', 35.0]] to [['ad_41', 'scope_760', 80.0]]; constraint exclusion: {"ad": "ad_42", "scope": "scope_761", "basis": "client_instruction", "quote": "Skip any market where the ad has not yet banked 100 kept switcher orders.", "source_id": "", "reason": "ad_42 in Texas (scope_761) has only 8; constraint min_outcomes: {"value": 100, "quote": "Skip any market where the ad has not yet banked 100 kept switcher orders.", "verified": "verbatim"}; answer corrected 1 time(s) after Python's check |
