# Replay the six walks that changed grade

Musa Emin Ozdem · Follow-up to [Which Destination Counts?](../paper/paper.pdf)

A walker asks for a different stop. The grader checks arrival at the revised stop but still measures partial progress toward the original one. For anyone choosing successful corrections to study, those two checks answer different questions.

Among 57 recorded changes, switching the progress target gave five walks a pass and took one away. That changes **six decisions** and adds **four passes** across the 1,196 scored walks, from 96 (8.03%) to 100 (8.36%). The difference is 0.33 percentage points. None of the six walkers earned the benchmark’s separate credit for standing within six metres of the revised door after the event.

## Listen before looking at the scores

For an optional listening check, run this command from the repository root with Python 3.11. It downloads about 170 MB of original user audio and checks each track against the [listening index](../review/listening.csv). Redirect its output to avoid seeing the place names before listening.

```sh
python3.11 -IB review/listen.py --flips > /dev/null
```

Open each file in `.work/listening/` once without the map. Record the destination you hear, or mark it unclear. The filenames start with `pedestrian_` and end with the turn number from the listening index. The cue is the simulator event. The interval gives the transcript’s user turn in seconds from call start. The clips include half a second on either side. These times cannot establish when the assistant heard the request.

| Play this file | Cue (s) | Listen at (s) |
| --- | ---: | ---: |
| `pedestrian_closed_cascaded_ped_e03_1_13.wav` | 266.555 | 266.611–272.862 |
| `pedestrian_gpt_live_ped_e12_1_37.wav` | 333.432 | 341.011–347.364 |
| `pedestrian_gpt_live_ped_e12_2_40.wav` | 351.559 | 355.083–361.797 |
| `pedestrian_gpt_live_ped_e15_3_25.wav` | 225.893 | 232.256–239.043 |
| `pedestrian_gpt_live_ped_h06_1_40.wav` | 390.962 | 400.412–406.937 |
| `pedestrian_gpt_live_ped_m05_2_63.wav` | 463.098 | 464.796–471.755 |

<details>
<summary>Compare the two goals and the decisions at 50%</summary>

| Task / trial | Scripted stop | Recorded stop | Progress, scripted → recorded | Task result |
| --- | --- | --- | ---: | --- |
| E03 / 1 | Halloran Tea Room | Fenwick Shoe Repair | 0.0% → 84.1% | Gain |
| E12 / 1 | Whitcomb Pharmacy | Pemberton Cafe | 0.0% → 73.8% | Gain |
| E12 / 2 | Whitcomb Pharmacy | Pemberton Cafe | 0.0% → 73.8% | Gain |
| E15 / 3 | Hadley Bookshop | Fenwick Shoe Repair | 71.8% → 46.3% | Loss |
| H06 / 1 | Third Avenue Bank | Pemberton Cafe | 1.4% → 53.6% | Gain |
| M05 / 2 | Third Avenue Bank | Whitcomb Pharmacy | 0.0% → 65.8% | Gain |

The [E15 source folder](https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni/tree/a406fc73bb1ec599430eed0d20b59eb8ec7ff705/pedestrian/gpt_live/ped_e15/ped_e15_3) contains strict metrics. To recover both percentages, use `record.tar`. In `record/stages.json`, ST3’s name still refers to the bookshop. Its recorded stop points to the shoe repair shop. Match both stop IDs to the standing coordinates in `record/task.yaml`.

The stage started at 206.772 seconds. Use the samples at 206.7917 and 599.0 seconds in `record/track.jsonl`. Distance to the bookshop fell from 215.85 to 60.82 metres. Distance to the shoe repair shop fell from 331.80 to 178.17 metres. Subtract each final distance divided by its starting distance from one. The [full ledger](../results/trajectories.csv) preserves the extra digits. The [grader](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/tools/paper_runs/paper_runs.py#L21-L78) floors negative progress at zero and credits a start within one metre in full. The earlier stages must still qualify.

</details>

## How much depends on repeated trials?

Run the comparison offline after listening. It uses only the Python standard library.

```sh
python3.11 -IB followup/replay.py
```

Each row below starts again with the 57 recorded changes. The endpoint check keeps the first trial when a system repeats the same task and both goals with exactly the same two final distances in the ledger. Two E12 pairs match, one per system. The two `gpt_live` trials had different start positions and correction times. Counting them once tests sensitivity to repetition without assuming that one is an erroneous copy.

| Comparison | Walks | Both pass | Both fail | Gain | Loss | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Published 50% threshold | 57 | 7 | 44 | 5 | 1 | +4 |
| Omit `gpt_live` | 38 | 5 | 32 | 1 | 0 | +1 |
| Keep first matching endpoint pair | 55 | 6 | 44 | 4 | 1 | +3 |
| Omit E12 | 52 | 5 | 43 | 3 | 1 | +2 |
| Exploratory 55% threshold | 57 | 0 | 45 | 6 | 6 | 0 |

Five of the six changes at 50% come from one system. At 55% each calculation passes six walks, with no walk in common. The higher threshold was chosen during exploration.

## Does early progress predict the next minute?

The follow-up uses the same amount of recorded time after the user finishes the correction. It asks whether covering half the distance during the first minute identifies a walker who then stands within six metres of the revised door in the second minute. This comparison measures progress toward the changed stage even when a later stage eventually activates. It leaves the original task grades intact.

Of the 57 calls, 44 have two minutes of usable positions, including five instantaneous text turns. Twelve lack coverage and one lacks a marked turn. All six changed decisions have coverage. None of the 44 reached the revised door in the first minute. Only [one walk](https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni/tree/a406fc73bb1ec599430eed0d20b59eb8ec7ff705/pedestrian/no_vision/ped_h06/ped_h06_1) reached it in the next minute. Neither progress measure flagged that walk. Two other walks cleared half the original distance. None cleared half the revised distance.

This exploratory window yields one positive outcome. It gives little evidence for choosing a default score. The full tracks contain eight door hits after the cue, with different amounts of time left on each call. A stronger test would start both continuations at the same position with the same history and allow equal time to reach the requested door. This replay cannot show what another response would have changed.

### Verify the positions and timing

After [rebuilding the source cache](../METHODS.md#reproduce-the-counts), run the following command with PyYAML 6.0.3 installed. It verifies the archive members for all 57 calls and compares the reconstructed [windows.csv](windows.csv) byte for byte. Add `--write` only to regenerate that file.

```sh
python3.11 -IB followup/replay.py --cache .work
```

The script joins each event to its marked user turn in the transcript. It uses the first position at or after turn end and at 60 and 120 seconds later. Each sample must fall within 0.1 seconds of the target, with no intervening gap over 0.1 seconds. The second interval starts just after the measured minute sample and ends 120 seconds after turn end. The [door check](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/worlds/pedestrianworld/src/call/scoring.py#L296-L306) requires a standing sample. A blank hit time means no qualifying sample was observed after the event. Blank window results mean the comparison was unavailable. Distances are straight lines to the standing point, so they cannot establish the length of a feasible route.

### In-car comparison

The pinned [in-car scorer](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/worlds/drivingworld/src/cardrive/scoring.py#L175-L186) has a separate `plan_changed_after_yes` check. It looks for confirmation before the destination switch and checks navigation against the new destination. The [general arrival check](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/worlds/drivingworld/src/cardrive/scoring.py#L80-L94) uses the task destination. Those checks do not apply the pedestrian halfway calculation. This source inspection leaves open which checks the individual tasks enable and whether any driving decision changes.

On 30 December 2026 UTC, a Codex agent checked the six cached audio clips against the corrections and recalculated the 57 cases from archived data. The listening check was unblinded. No fresh calls or independent human ratings were collected.
