# Evaluation

Run evaluated: `output_run1.csv`, traces `trace_20261213T041806`

## Contract checks

- Header matches the output contract: yes
- Rows: 9; scored requests: 6; missing case_ids: none; unexpected case_ids: none

## Summary

- PASS: 4  WARN: 2  FAIL: 0

Most common issues:

- 1 x model did its own arithmetic (verified correct, should have used the c
- 1 x analyst answer check

## Agent behaviour (from traces)

- Analyst rounds per case: {2: 2, 3: 3, 4: 1}
- Cases where the analyst replaced the baseline plan: 0
- Cases using each tool: get_ad_limits 3, get_report_history 3, inspect_creative 3, get_video_segments 3, get_ab_test 1, test_feasibility 1

## Verdicts

| case_id | verdict | evidence | reasoning | decision | steps |
|---|---|---|---|---|---|
| case_150 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 127.811502, exact 127.811502, used greedy; analyst rounds 4, tool calls 9: get_ad_limits, get_ad_limits, get_ad_limits, get_ad_limits, get_report_history, get_report_history, get_report_history, get_report_history, get_report_history; analyst's constraints changed the plan from [['ad_50', 'scope_723', 62.0], ['ad_51', 'scope_724', 35.0]] to [['ad_51', 'scope_724', 35.0]]; constraint exclusion: {"ad": "ad_50", "scope": "scope_723", "basis": "client_instruction", "quote": "Our reseller agreement for the Northeast has ended, so keep every dollar out of that region for now.", "source_id": "", "reason": "Client ins; constraint exclusion: {"ad": "ad_51", "scope": "scope_723", "basis": "client_instruction", "quote": "Our reseller agreement for the Northeast has ended, so keep every dollar out of that region for now.", "source_id": "", "reason": "Client ins; 7 tool call(s) rejected for invalid arguments |
| case_201 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 14.421839, exact 14.421839, used greedy; analyst rounds 3, tool calls 3: get_report_history, get_report_history, get_report_history; analyst's constraints changed the plan from [['ad_41', 'scope_760', 80.0], ['ad_42', 'scope_761', 35.0]] to [['ad_41', 'scope_760', 80.0]]; constraint exclusion: {"ad": "ad_42", "scope": "scope_761", "basis": "client_instruction", "quote": "Skip any market where the ad has not yet banked a hundred kept switcher orders.", "source_id": "", "reason": "ad_42 in scope_761 has only 80 ; answer corrected 1 time(s) after Python's check |
| case_71 | WARN | ok | model did its own arithmetic (verified correct, should have used the calculate tool): ['559', '560'] | ok | checked 21 citations; allocator certificate: greedy 15.093844, exact 15.093844, used greedy; analyst rounds 3, tool calls 8: inspect_creative, inspect_creative, get_video_segments, get_video_segments, get_ab_test, get_ad_limits, get_ad_limits, test_feasibility |
| case_86 | PASS | ok | ok | ok | checked 21 citations; allocator certificate: greedy 20.418478, exact 20.418478, used greedy; analyst rounds 2, tool calls 4: inspect_creative, inspect_creative, get_video_segments, get_video_segments |
| case_37 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 11.312651, exact 11.312651, used greedy; analyst rounds 2, tool calls 3: get_report_history, get_report_history, get_report_history |
| case_236 | WARN | ok | analyst answer check: proposed test ['ad_13 current opening (drink/phone/coffee swirl)', 'ad_13 variant opening with pickup-time selector at 00:00']: the decision rule does not name the primary metric | ok | checked 15 citations; allocator certificate: greedy 16.388522, exact 16.388522, used greedy; analyst rounds 3, tool calls 4: get_ad_limits, get_ad_limits, get_video_segments, inspect_creative; analyst's constraints changed the plan from [['ad_12', 'scope_1179', 130.0]] to [['ad_13', 'scope_1179', 105.0]]; constraint exclusion: {"ad": "ad_12", "scope": "scope_1179", "basis": "evidence", "quote": "", "source_id": "ad-limit_629", "reason": "Latest placement approval (ad-limit_629) requires video showing a working pickup-time choice; ad_12 has med; answer corrected 2 time(s) after Python's check |
