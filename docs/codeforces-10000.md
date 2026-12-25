# Codeforces data check for 10,000 users

Snapshot cutoff was 2026-12-24 12:07:57 UTC. Each example starts at the first visible solo submission to a programming problem, on or after 1 January 2025 UTC. A solve means an OK verdict within seven days, including the first submission.

| Sampling rating | Users | With examples | Examples | First try OK | Solved in 7 days |
|---|---:|---:|---:|---:|---:|
| under 1000 | 2,000 | 1,789 | 240,551 | 137,574 | 217,321 |
| 1000–1199 | 2,000 | 1,909 | 342,955 | 196,322 | 315,246 |
| 1200–1399 | 2,000 | 1,928 | 406,132 | 237,596 | 375,625 |
| 1400–1599 | 2,000 | 1,927 | 425,075 | 251,095 | 396,720 |
| 1600+ | 2,000 | 1,942 | 481,509 | 293,495 | 453,075 |
| Total | 10,000 | 9,495 | 1,896,222 | 1,116,082 | 1,757,987 |

**92.7%** of examples ended in a solve. Always predicting success would get that same share correct while failing to identify anyone who struggled. This is why we will measure ranking and calibration.

Previous samples and their snapshot cutoff were preserved.

## Chronological split before training

Validation starts 1 January 2026 UTC. Testing starts 1 July 2026 UTC. The gap row contains examples excluded because their seven-day windows touch or cross a boundary.

| Period | Users with examples | Examples |
|---|---:|---:|
| Train | 9,417 | 1,367,180 |
| Validation | 5,465 | 304,693 |
| Test | 4,380 | 191,916 |
| Gap | 3,149 | 32,433 |

A user may appear in multiple periods. Each example appears once. These counts precede any model-specific feature checks.


The cache contains 11,698,143 individual programming submissions and 530,236 rating updates.
There were 0 unavailable handles replaced within their groups,
0 accounts with no retained submissions and 0 with no rating updates.
For 0 accounts the sampling rating and timestamp could not be confirmed against the downloaded rating history.

We excluded 3,452,977 user–problem pairs first seen before 2025,
6,502 without seven full days of follow-up and 1 with unresolved verdicts in the window.
Of the remaining examples, 0 lacked a strictly earlier rating update.
641,905 succeeded after an unsuccessful first submission.

These are historical counts. Model accuracy is still unknown. People who read a problem and never submit are invisible here.
Each rating group has the same number of users. Frequent submitters contribute more examples. Active contestants may behave differently from new students.
See [the study notes](../NOTES.md#milestone-12--codeforces-data-pilot) for sampling and limitations.
