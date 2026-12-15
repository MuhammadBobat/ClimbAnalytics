# 0.5.4a automatic actions on the CSF (time is UK local)

| time | job ID | action and reason |
|---|---|---|
| 22:24 | 26472096 | submitted hold_probe to gpuA_test (1 GPU, 12 cores, 30 min): environment and timing test, not an arm |
| 22:27 | 26472096 | probe failed (my script lacked a __main__ guard); no arm affected |
| 22:27 | 26472291 | resubmitted hold_probe to gpuA_test after the fix, data on node-local disk |
| 22:32 | 26472510 | hold_smoke on gpuA_test, 3 min limit: deliberate time-out to test resume across jobs; not an arm |
| 22:36-22:45 | 26472742, 26472919 | smoke tests: resume across two jobs after a time-out worked; evaluation job run with validation photos standing in for test (test set not used); their files removed |
| 22:49 | B=26473472, 26473473, 26473474 | arm B and its two resume-on-failure follow-ups, gpuL, 1 GPU, 6 cores, 40 GB, 4 h each |
| 22:49 | C1=26473475, 26473476, 26473477 | arm C stage 1, same, 3.5 h each |
| 22:49 | A=26473478, 26473479, 26473480 | arm A, starts after B's jobs end, 2.5 h each |
| 22:49 | C2=26473481, 26473482, 26473483 | arm C stage 2, starts after C1's jobs end, 2.5 h each |
| 22:49 | EVAL=26473484 | one CPU job (multicore_small): test each finished arm once, after all arm jobs end |
| 22:53 | 26473472, 26473475 | check: B (started 22:50) and C stage 1 (started 22:52) running, both on NVIDIA L40S; no action |
| 00:54 | 26473472, 26473475, 26473481 | check: C stage 1 finished (100 epochs, exit 0); C stage 2 running since 00:42 (359/2000 epochs); B running (75/100 epochs); no failures, no action |
| 02:55 | 26473472-26473484 | check: all four training runs finished (exit 0, no resume) and the test job ran once per arm; checkpoints, logs and tables copied to the Mac, checksums match; follow-up jobs never ran; no arm chosen |
