# What happens if the next request interrupts the clock?

Musa Emin Ozdem · ScienceToStartup · Follow-up to [Which Destination Counts?](../../paper/paper.pdf)

A benchmark maintainer wants to check that a walker stopped at the new door for a full second. When should the clock stop? In five of the eight walks that earned arrival credit, the next request came within 0.11 seconds after the walker stopped. Each stop continued through the request. Their full durations ranged from 19.46 to 48 seconds.

Take [E03, trial 1, gpt_live](https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni/tree/a406fc73bb1ec599430eed0d20b59eb8ec7ff705/pedestrian/gpt_live/ped_e03/ped_e03_1). After the user changed plans, the walker stood near the original door for 37.71 seconds. The first standing sample at the revised door came at 579.6667 seconds. The next request came at 579.726. The walker stayed at the revised door through the last sample at 599.9583. A clock that stops with the next request credits the original door alone. [Check the eight timelines](boundaries.csv).

## A rule for evaluating stops

If the test requires a full second, let a stop that began before the next request finish. End it when the walker moves, leaves the radius or disappears from the track for more than 0.1 seconds. A later return cannot finish a previous stop. Keep a separate flag for visits to both doors.

Among 57 calls with recorded changes of plan, the [published rule](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/worlds/pedestrianworld/src/call/scoring.py#L296-L306) credits any standing sample within six metres of the revised door after the cue. It gives eight credits. The table applies each alternative to both doors, starting at the cue.

| What counts within six metres | Revised only | Both | Original only | Neither observed |
|---|---:|---:|---:|---:|
| Any position before the next request | 7 | 1 | 5 | 44 |
| Standing before the next request | 7 | 1 | 0 | 49 |
| A full second standing before the next request | 3 | 0 | 1 | 53 |
| A full second allowing the same stop to continue | 7 | 1 | 0 | 49 |
| Five seconds allowing the same stop to continue | 7 | 1 | 0 | 49 |

Two calls had no position samples after the cue. Both appear in “Neither observed.” The other 55 had at least one uninterrupted second of position samples. The [planned comparison](plan.md) leaves **three of eight** at the revised door alone when the whole second must fit before the next request. The rule allowing a stop to continue restores five visits, including the one to both doors. We extended the planned timing check to both doors across all 57 calls as a diagnostic.

With that extension, a three-metre radius gives three revised-door visits. Ten metres gives nine. Starting at the end of the user’s correction gives the same six-metre counts for observed visits across the 56 calls with a matched turn. All eight original credits come from [two tasks](tasks.csv). The simulator may use the same arrival to advance the stage. A long stop can include time spent listening to another request. These observations cannot establish whether a walker intended to comply, or which duration people would consider a successful arrival.

## How much does the one-second threshold matter?

*Additional analysis from 1 January 2027. OpenAI Codex prepared the calculation and tests for Musa Emin Ozdem.*

A stop qualifies when its sampled duration is at least the threshold. At six metres, cutting the clock at the next request leaves the same three revised-door stops for any minimum duration above 0.0834 seconds through 1.2917 seconds. For instance, changing the requirement from one second to half a second would restore none of the five stops. Letting an uninterrupted stop finish preserves all eight through 19.4584 seconds, including the visit to both doors.

We rechecked [the first second of each stop](continuity.csv) against the hashed position logs. All five restored stops had 25 consecutive standing samples within six metres, with no observed gap longer than 0.0417 seconds. In E03 trial 1 (gpt_live), the standing samples at the revised door before the request spanned 0.0416 seconds. The next request came 0.0593 seconds after the first sample. The original door still qualified. Letting the revised stop finish gave both doors credit. The samples cannot establish behavior between observations or the walker’s intent.

The [duration table](durations.csv) shows every interval where the counts stay constant, starting at the cue. Both ends count, in microseconds. A blank upper limit covers every longer threshold. Zero requires a standing sample. These extra comparisons describe the recorded walks. They cannot tell us how long a user expects a walker to wait.

Run `python3.11 -IB followup/arrival-check/durations.py` and `python3.11 -IB followup/arrival-check/test_durations.py` from the repository root to compare the timelines with the recorded spans and check the thresholds.

## Reproduce it

From the repository root with Python 3.11 or later, verify the archived comparisons and run five synthetic tests offline.

```sh
python3.11 -IB followup/arrival-check/check.py
python3.11 -IB followup/arrival-check/test_rule.py
```

To check the positions, first rebuild the public cache using the [source instructions](../../METHODS.md#reproduce-the-counts). Run these commands in the environment with PyYAML. The second calculation checks every sampled state, distance and gap through the first full second, then groups adjacent sample indices separately for each door on the eight credited walks. In continuity.csv, before_span_us ends at the last sample before the next request or the first sample proving one second, whichever comes first.

```sh
python3.11 -B followup/arrival-check/check.py --cache .work
python3.11 -B followup/arrival-check/boundaries.py --cache .work
```

[Profiles](profiles.csv) give the longest sampled standing span per door in microseconds. A value of −2 means no in-radius position, −1 means no stand among in-radius positions, and 0 denotes a single standing sample. In the two `across` columns, −2 means no qualifying span crossed the next request. The [60 comparisons](results.csv) use the current leg, the full remaining track or the leg plus an uninterrupted stop across the boundary (`carry`). The `under_1s` column includes empty windows and uses the original leg for `carry`. With no later request the leg runs to the final sample.

[Bhosale and colleagues](https://arxiv.org/abs/2612.14354v1) created [DuplexWorld-Omni](https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni/tree/a406fc73bb1ec599430eed0d20b59eb8ec7ff705). OpenAI Codex prepared this analysis for Musa Emin Ozdem using archived simulated calls. No new human evaluations took place. [Reuse and attribution](../../NOTICE.md)

*1 January 2027. GPT-6.2 Sol and GPT-6.1 Terra reviewed selected passages and calculations. These automated checks add no independent human observations.*

## What did the human panel check?

[Four reviewers, five settings and 15 pedestrian tasks](panel/) shows how much the published average can establish. The independent boundary check in this folder is specific to the credited records in the pinned archive. The first qualifying sample in those records begins the relevant stop. A general scorer must also consider a later stop when an initial visit lasts less than a second.

## Could the panel have seen all five changed calls?

**At least three of the five changed calls fall outside a sample of one run per task.** The [timing records](boundaries.csv) and [continuous sample spans](continuity.csv) put two calls in `ped_e03` and three in `ped_h06`. On those calls the walker was standing before the next request and completed a second only after it arrived.

Even if the original panel selected a changed call from each task, that would cover two of five. This bound assumes the same task identifiers and at most one run per task in the published sample. We do not know which runs the panel saw or what the reviewers thought about either time rule. The [task totals](tasks.csv) provide a second check on the two changes and three changes respectively. The panel evaluated the original scores. A separate review of the five calls would need to ask specifically about continuing a stop across the next request.

Run `python3.11 -IBO decision_check.py` in this folder for the [offline calculation](decision_check.py). This exploratory check uses existing records. OpenAI Codex prepared it for Musa Emin Ozdem with input from GPT-6.2 Sol and GPT-6.1 Terra.

### Reuse check

A two-to-two tie earns half credit. A three-to-one majority in favor earns full credit. If a pair of reviewers gives constant identical votes, its κ is undefined. The search now skips that entire assignment and checks the rest. It never averages five of six pairs. The released counts are unchanged.
