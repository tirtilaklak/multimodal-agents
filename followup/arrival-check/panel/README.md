# What did four reviewers tell us about the 15 pedestrian tasks?

Musa Emin Ozdem · ScienceToStartup · 1 January 2027

A maintainer deciding when to count a stop at a new door might look to the benchmark’s human review. Four people independently checked whether each run’s stage and cue scores matched the events. The published average was 89.2% across five settings. **The pedestrian tasks alone could account for as few as 8 or as many as 15 credits out of 15.** The paper gives no vote on the proposed one-second rule. [Bhosale et al., DuplexWorld-Omni v1, Appendix D.1](https://arxiv.org/html/2612.14354v1#A4.SS1)

## A bound that needs only the average

[Table 8](https://arxiv.org/pdf/2612.14354v1#page=24) lists one sampled run for each of 65 tasks. Fifteen were pedestrian tasks. Three or four yes votes earned one point, a tie earned half a point and the other outcomes earned zero. If all 65 tasks count equally, only 58 points round to 89.2% at the stated precision. The other 50 tasks could contribute at most 50, leaving at least 8 points for pedestrians. Either endpoint is possible from the aggregate, giving a range of **53.3% to 100%**. This is arithmetic on the reviewed sample. It says nothing about how often a fresh sample would fall in the same range.

Those 15 tasks and the 57 calls with a change of destination have different selection rules. The paper does not tell us how many of the 15 included such a change. The review of simulator behaviour in [Appendix C.5](https://arxiv.org/html/2612.14354v1#A3.SS5) asked a different question.

## How much disagreement could the average hide?

The paper gives two measures that adjust for chance agreement. Suppose all four reviewers rated every task once, the authors used standard Fleiss’ κ with pooled margins, and the six pairwise Cohen’s κ values used each pair’s own margins and were averaged before rounding. The calculator matches the three published point estimates, rounding each to its displayed precision. It finds two possible distributions across the entire sample.

| Possible distribution | 0 yes | 1 yes | 2 yes | 3 yes | 4 yes | At least 3 yes | Any split |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 0 | 3 | 8 | 6 | 48 | 54 | 17 |
| B | 0 | 1 | 12 | 1 | 51 | 52 | 14 |

These are conditional possibilities. Neither row describes observed ballots. In A, 54 full credits and eight half credits give 58. In B, 52 full credits and twelve half credits give the same 58. Both still allow 8 to 15 pedestrian credits. Counting only strict majorities, the possible pedestrian range widens to 2–15 across both cases.

The paper also reports a 95% interval of ±6.6 percentage points. The [main evaluation](https://arxiv.org/pdf/2612.14354v1#page=8) describes bootstrapping across tasks with three runs. Appendix D.1 uses one sampled run per task and does not specify a separate interval algorithm. A simple normal approximation using the sample standard deviation of task credits gives half-widths of 6.26 points in A and 5.48 in B. **We did not reproduce the reported interval.** We used no interval constraint to choose either row. A different weighting, agreement implementation or interval calculation could change the interpretation.

## How to check the calculation

Take the histogram of tasks with zero through four yes votes. There are 2,040 histograms that give 58 credits. If Y counts all yes votes and D sums k × (4 − k) over tasks with k yes votes, Fleiss’ κ is 1 − 260D / [3Y(260 − Y)]. Exactly 26 histograms round to 0.28.

For each, the program distributes counts over the 16 possible binary response patterns. Renaming the four slots leaves agreement unchanged, so it can inspect fewer permutations. If slots i and j have a and b no votes, and differ on d tasks, their Cohen’s κ is 1 − 65d / [65(a + b) − 2ab]. Only two histograms can yield a mean in [0.205, 0.215). Widening this band to [0.20, 0.22] to allow for rounding each pair first adds no candidates. The code uses integer comparisons at both cutoffs. Synthetic frequency tables in the tests demonstrate feasibility independently.

Run these commands from this folder with Python 3.11. The checks run offline with the standard library.

```sh
python3 -IB test_panel.py -v
python3 -IB panel.py
```

The [expected output](expected.json) records the input values and results. To check the source bytes too, download the [v1 paper](https://arxiv.org/pdf/2612.14354v1) and run `python3 -IB panel.py --source /path/to/paper.pdf`. The check verifies the file digest. The point estimates were transcribed from pages 27–28. A reader can compare them with the source directly.

The useful next test would show reviewers the same changed-destination clips without revealing the scoring rule, ask which door the walker reached and allow “unclear.” Keep separate counts for visits to both doors and for stops that cross the next request.

OpenAI Codex prepared this calculation and its tests for Musa Emin Ozdem using the published summaries. No new participants took part.
