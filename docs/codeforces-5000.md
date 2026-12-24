# Codeforces data check for 5,000 users

Snapshot cutoff was 2026-12-24 12:07:57 UTC. Each example starts at the first visible solo submission to a programming problem, on or after 1 January 2025 UTC. A solve means an OK verdict within seven days, including the first submission.

| Sampling rating | Users | With examples | Examples | First try OK | Solved in 7 days |
|---|---:|---:|---:|---:|---:|
| under 1000 | 1,000 | 895 | 119,552 | 68,096 | 107,932 |
| 1000–1199 | 1,000 | 943 | 174,874 | 100,087 | 161,126 |
| 1200–1399 | 1,000 | 963 | 194,544 | 114,004 | 179,777 |
| 1400–1599 | 1,000 | 960 | 202,385 | 118,865 | 188,578 |
| 1600+ | 1,000 | 970 | 238,968 | 146,032 | 225,025 |
| Total | 5,000 | 4,731 | 930,323 | 547,084 | 862,438 |

**92.7%** of examples ended in a solve. Always predicting success would get that same share correct while failing to identify anyone who struggled. This is why we will measure ranking and calibration.

Previous samples and their snapshot cutoff were preserved.

## Chronological split before training

Validation starts 1 January 2026 UTC. Testing starts 1 July 2026 UTC. The gap row contains examples excluded because their seven-day windows touch or cross a boundary.

| Period | Users with examples | Examples |
|---|---:|---:|
| Train | 4,693 | 675,424 |
| Validation | 2,714 | 146,436 |
| Test | 2,135 | 93,216 |
| Gap | 1,545 | 15,247 |

A user may appear in multiple periods. Each example appears once. These counts precede any model-specific feature checks.


The cache contains 5,764,778 individual programming submissions and 265,583 rating updates.
There were 0 unavailable handles replaced within their groups,
0 accounts with no retained submissions and 0 with no rating updates.
For 0 accounts the sampling rating and timestamp could not be confirmed against the downloaded rating history.

We excluded 1,712,703 user–problem pairs first seen before 2025,
3,182 without seven full days of follow-up and 1 with unresolved verdicts in the window.
Of the remaining examples, 0 lacked a strictly earlier rating update.
315,354 succeeded after an unsuccessful first submission.

These are historical counts. Model accuracy is still unknown. People who read a problem and never submit are invisible here.
Each rating group has the same number of users. Frequent submitters contribute more examples. Active contestants may behave differently from new students.
See [the study notes](../NOTES.md#milestone-12--codeforces-data-pilot) for sampling and limitations.
