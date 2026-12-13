# Evaluation

Run evaluated: `live_output.csv`, traces `20261213T033138`

## Contract checks

- Header matches the output contract: yes
- Rows: 5; scored requests: 5; missing case_ids: none; unexpected case_ids: none

## Summary

- PASS: 3  WARN: 0  FAIL: 2

Most common issues:

- 1 x rationale says not to fund ad_50 (Northeast) but the plan funds ad_50/
- 1 x rationale says not to fund ad_42 (Texas) but the plan funds ad_42/scop

## Agent behaviour (from traces)

- Analyst rounds per case: {2: 1, 3: 4}
- Cases where the analyst replaced the baseline plan: 0
- Cases using each tool: get_ab_test 4, get_report_history 2, inspect_creative 2, get_video_segments 2, allocate 1, get_brief 1, get_ad 1, test_feasibility 1

## Verdicts

| case_id | verdict | evidence | reasoning | decision | steps |
|---|---|---|---|---|---|
| case_150 | FAIL | ok | ok | rationale says not to fund ad_50 (Northeast) but the plan funds ad_50/scope_723: "Do not fund ad_50 in the Northeast due to the lapsed distributor contract." | checked 13 citations; allocator certificate: greedy 569.219512, exact 569.219512, used greedy; analyst rounds 3, tool calls 3: get_brief, get_ab_test, allocate |
| case_201 | FAIL | ok | ok | rationale says not to fund ad_42 (Texas) but the plan funds ad_42/scope_761: "Do not fund ad_42 in Texas (scope_761) because its delivery shows only 80 orders, below the client's 100-order minimum." | checked 13 citations; allocator certificate: greedy 16.542794, exact 16.542794, used greedy; analyst rounds 3, tool calls 3: get_report_history, get_report_history, get_ab_test |
| case_71 | PASS | ok | ok | ok | checked 21 citations; allocator certificate: greedy 15.093844, exact 15.093844, used greedy; analyst rounds 3, tool calls 8: get_ab_test, inspect_creative, inspect_creative, get_video_segments, get_video_segments, get_ad, get_ad, test_feasibility |
| case_86 | PASS | ok | ok | ok | checked 21 citations; allocator certificate: greedy 20.418478, exact 20.418478, used greedy; analyst rounds 3, tool calls 5: inspect_creative, get_video_segments, inspect_creative, get_video_segments, get_ab_test |
| case_37 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 11.312651, exact 11.312651, used greedy; analyst rounds 2, tool calls 3: get_report_history, get_report_history, get_report_history |
