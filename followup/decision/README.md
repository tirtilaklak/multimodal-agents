# Can a lower progress cutoff recover the walks that reached the new door?

Musa Emin Ozdem · Exploratory follow-up to [Which Destination Counts?](../../paper/paper.pdf)

A curator looking for examples of successful corrections should start with the benchmark’s [door check](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/worlds/pedestrianworld/src/call/scoring.py#L296-L306). Among 57 simulated walks with a recorded change of plan, eight walkers stood within six metres of the revised door after the cue. **No positive progress cutoff recovers more than three of those eight walks.**

## Why lowering the cutoff stops helping

In all eight cases, the walker changed plans during stage two and reached the revised door before stage three began. The time between the first qualifying position and the next request ranged from 0.0593 to 56.512 seconds. The [task grader](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/tools/paper_runs/paper_runs.py#L21-L78) measured progress on that next leg. Five walkers ended at least as far from its goal as they began. All five received zero progress.

At the published halfway cutoff, the scripted goal selects eight walks and the recorded goal selects twelve. Both lists miss all eight door events. We held the other grading rules fixed and tried every distinct selection a cutoff from zero to one can produce. Each cell below gives the smallest shortlist containing exactly the indicated number of door events. A curator reviews the entire shortlist, including ties.

| Door events recovered exactly | Scripted goal | Recorded goal |
|---|---:|---:|
| 1 of 8 | 12 walks | 15 walks |
| 2 of 8 | 13 | 16 |
| 3 of 8 | 16 | 26 |
| 4 to 7 of 8 | Unattainable | Unattainable |
| 8 of 8 | 54 | 54 |

At zero the grader accepts even a walk that lost ground. One walk still fails an earlier stage. Two have no position after the last stage began, so neither gets progress credit. Neither had a recorded door event. We used the full available tracks for all 57 calls, including the 13 without a usable [two-minute comparison](../README.md). A gap can conceal movement.

## Would the next stage identify the same walks?

Of 30 changes at stage two, eight led to an active third stage. These were exactly the eight recorded hits. None of the 27 changes during stage three had a hit. The eight examples come from just two tasks, three from E03 and five from H06. A final-stage correction has no later stage to inspect. Stage activation and the door check also share simulator state. This agreement provides little reason to substitute one for the other on a fresh set of tasks.

## Reproduce the comparison

Run from the repository root with Python 3.11 or later. The check works offline.

```sh
python3 -B followup/decision/check.py
```

The script verifies the [walks](../../results/walks.csv), [distances](../../results/trajectories.csv) and [event times](../windows.csv). It sorts stored progress with ties intact and separately recalculates each selection from distances and stage checks. It tests zero separately and checks the halfway decisions against the published ledger. [Aggregate results](results.json) cover all 31 scripted and 36 recorded selections, including the empty sets. Use `--write` to regenerate them.

For a source replay, follow the [rebuild instructions](../../METHODS.md#reproduce-the-counts) and [timing checks](../README.md#verify-the-positions-and-timing) for [Bhosale et al.](https://arxiv.org/abs/2612.14354v1) and their [pinned release](https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni/tree/a406fc73bb1ec599430eed0d20b59eb8ec7ff705).

OpenAI Codex prepared this follow-up for Musa Emin Ozdem. No new calls or independent human reviews took place. [Reuse and attribution](../../NOTICE.md)
