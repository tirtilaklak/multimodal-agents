# What a passing walk means

A team checking whether a walker reached a requested stop needs to know when the benchmark awards progress credit. This audit compares two labels on the **same recorded interaction**. It then checks which stop the progress calculation uses when the simulated walker changes plans. Changing the calculation cannot tell us how a different assistant would have behaved.

## Reproduce the counts

From this directory, the first command below checks the derived files offline with standard Python. For the full run use Python 3.11, Git with partial-clone support (tested with 2.54.0), and the pinned packages. An existing virtual environment works.

```sh
python3.11 -B tests/test_release.py
python3.11 -m venv .work/venv
. .work/venv/bin/activate
python -m pip install -r requirements-audit.txt
python -B -m unittest discover -s tests -v
python -B src/analyze.py --fetch --out .work/replication
diff -r results .work/replication
```

The first run retrieves public inputs without a token. It uses a shallow Git fetch of small objects, five Parquet files and selected byte ranges from the original records. Allow several minutes and roughly 400 MB of transfer. No model, audio or video playback is required. Keep the private working cache in `.work/` out of any release. Run again without `--fetch` to use only cached inputs. Pass `--tables DIR` for an existing directory containing all five files listed in [data/tables.csv](data/tables.csv). Use `--tables-only --out .work/counts` for the five summary files that depend solely on the tables and small metrics records.

We used [Bhosale et al., DuplexWorld-Omni, v1](https://arxiv.org/abs/2612.14354v1), the [dataset revision](https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni/tree/a406fc73bb1ec599430eed0d20b59eb8ec7ff705) and [benchmark code revision](https://github.com/duplexworld/duplexworld-benchmark/tree/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni). The authors provide the simulator, conversations, original grading logic and records. This directory includes derived data, locators and checksums. It omits original recordings, transcripts and position logs.

## Design and denominators

The [initial plan](PROTOCOL.md) preceded the aggregate counts in this analysis. Earlier readers knew selected examples and had searched timeouts. The [trajectory check](TRAJECTORY-PLAN.md) followed the first counts. The [destination comparison](CHANGE-PLAN.md) followed discovery of one label change. These local files document the order of decisions. Their hashes identify the text and cannot independently establish when it was written. All results are retrospective.

We used every pedestrian interaction in the main test tables. Additional runs and rendered examples are outside that frame. The 45 tasks, nine systems and three possible trials give 1,215 slots. The release contains 1,197 calls. Nine audio-only tasks have one trial each, leaving 18 slots absent. The one void call, `pedestrian/no_audio/ped_m09/2`, ended in an agent service error. All 1,196 scored calls have paired results. No exclusion depends on a grade, ending, turn count or duration. The [exception list](results/exclusions.csv) includes the 18 absent slots so they cannot silently enter the denominator as failures.

We join on the interaction identifier, then check world, system, task and trial. Within each call we check item IDs, transcript turn numbers and tool-call indices for duplicates. We compare speaker counts, tool counts, call duration, ending, grade summaries, individual stage credits and included cue counts against the corresponding rows. A missing required input or inconsistent total stops the run. All five table hashes, 1,197 metrics hashes and the selected archive member hashes are available in [tables](data/tables.csv), [metrics](results/metrics_sha256.csv), [archive checks](results/archive_sha256.csv) and [additional checks](results/untriggered.csv).

For a source ID of the form `pedestrian/SYSTEM/TASK/TRIAL`, open `pedestrian/SYSTEM/TASK/TASK_TRIAL/` under the pinned dataset. Each folder has a metrics file, a manifest and an uncompressed record archive. We verify the tar headers and each selected member against the matching manifest. The range offset is zero-based. The archive table reports the range covering the stage report, task, track and transcript. When present, event and outcome digests refer to separate reads. The two archive tables overlap on one call.

## Two grades on one interaction

The strict grade requires all three stage checks. The [world checker](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/worlds/pedestrianworld/src/call/scoring.py#L98-L132) records a stage request separately from completion. A via stage can pass by crossing a waypoint radius. A destination stage uses a [door, street side and stopping check](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/worlds/pedestrianworld/src/call/scoring.py#L209-L249). We use the recorded strict checks. We did not rerun the street simulator or certify physical arrivals independently.

For 955 scored files the ordinary stage and task fields are strict. Another 241 already use the clock-fair grade and retain the original checks in `passed_strict`, `stages_passed_strict` and `pass_task_strict`. Using only the ordinary fields would miss eight disagreements. The published columns come from the stage items and agree with the interaction summaries. The three cue results are separate. For the additional conjunction we require every **scored** cue to pass, excluding 83 unscored text-input cue rows and 93 audio-only cue rows. We do not reinterpret why a cue was absent.

| Of 1,196 scored walks | Strict pass | Strict failure |
| --- | ---: | ---: |
| Published pass | 21 | 75 |
| Published failure | 0 | 1,100 |

The published grade credits 736 of 3,588 stages. Strict checks credit 611. All 125 extra stage credits occur in the 75 published-only passes. In 50 of these, ST1 passed strictly, ST2 was active and incomplete, and ST3 never activated. In 25, both earlier stages passed and ST3 was active but incomplete. Seventy-four hit the call cap. One ended with `user_done`. The [clock-fair implementation](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/tools/paper_runs/paper_runs.py#L21-L78) has no timeout condition.

The primary rate pools calls. We also apply the [authors’ aggregation](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/tools/results/reproduce_tables.py#L64-L106) per system by averaging trials within each task, then the 45 tasks. This reproduces all nine pedestrian values in [Table 5](https://arxiv.org/html/2612.14354v1#S5.T5). Our equal average of the nine system rates gives 8.23% published and 2.06% strict. These differ from the pooled 8.03% and 1.76%. Requiring all included cues as well leaves 23 published and 10 strict passes. Excusing inactive stops but requiring two or more active stops and strict completion of every active stop leaves 21.

The four previously inspected tasks are `ped_e02`, `ped_e04`, `ped_e05` and `ped_h08`. The other 41 have 75 published and six strict passes among 1,094 scored calls. We grouped tasks by the exact final place name in the original ST3 title, taking the portion after “reach” and before the first comma. Removing all four previously inspected final places leaves 32 tasks, 855 calls, 60 published and six strict passes. Removing one of 17 final places at a time changes the paired difference to between 5.90 and 6.62 percentage points. These checks describe dependence on particular places. Shared scripts, geography and repeated trials limit generalization. No confidence interval over independent people or unseen cities is warranted by this census.

## Did the user already name the last stop?

For each task, we search ST1 and ST2 descriptions for the full final place name. We search individual user turns for each entire qualifying instruction, allowing preceding words in the same turn. We use contiguous word tokens after Unicode NFKC normalization and case folding. We require the turn to end by the recorded call end and to have positive duration for speech systems. Text and vision uses instantaneous user inputs. We report those separately. When both earlier stages match, the locator favors ST2. We also check the verbatim substring and a weaker name-only match.

Of 50 published-only passes with inactive ST3, 7 of 40 speech-input calls and 4 of 10 text-input calls contain the whole instruction. All 11 also match verbatim. The raw transcript marks each as an ST2 request. Both runtime legs and stage reports show no third request. Each second stage is a waypoint. The remaining 39 scripts do not name the final destination earlier. Name-only matching finds 21 calls, including ten outside the full-instruction group. The stricter check can miss paraphrases. A logged user instruction alone cannot establish playback, recognition or unchanged intent.

For these 11, we measured the closest recorded approach to the original final door and stand from the earlier of ST2 activation and that turn’s start. Every sampled door distance exceeds the configured five metres. The shortest is 10.40 m. A sampled minimum cannot certify the complete path. Two audio-only tracks end about 100 and 265 seconds before the recorded call end. One later user turn explicitly changes the named destination.

## What changes if the progress calculation follows a revised stop?

We verified all 75 published-only passes and all 57 scored calls with a fired `change_of_mind` cue. Eight overlap, giving 124 unique records. These are all the records in [trajectories.csv](results/trajectories.csv). Of 293 calls over 11 tasks that include that cue in the script, the 57 triggered cases span nine tasks. We checked the event, original and revised stop IDs, stage activation times and graded stage records. All 57 hit the cap. Thirty switches concern ST2 and 27 concern ST3. Eight ST2 switches precede an active ST3, leaving 49 changes to the last active stage.

For each stage the original formula uses the first track sample at or after its request and the final recorded sample. Measure the straight-line distances from both points to the scripted stand. Progress is the greater of zero and one minus final distance divided by initial distance. At an initial distance of one metre or less the rule uses one. Missing samples give no progress award. Only the last active, incomplete stage can earn half-distance credit. Every active stage must qualify and at least two stages must count, excluding excusals. Only when the full call passes does the grade add the progress and excused stages. Every reconstructed stage vector matched the published one in the 124 records. This subset cannot rule out missed progress awards among other published failures.

The comparison changes only the point used to calculate progress. The original calculation uses the stop in `task.yaml`. The alternative uses the stop in `stages.json` after a logged change. Both keep the same positions and strict checks. Of the 57 calls, seven pass both calculations, 44 fail both, five gain a pass and one loses a pass. The six changes span five tasks. Two calls have no track sample after last activation and receive no progress award in either version. Restricting to the 47 last-stage changes with samples preserves all six differences.

We also restart the distance calculation at the event, then separately at the beginning and end of the corresponding user turn. We require a scripted turn marker and the change sentence in the raw log. All 57 have an event. For 56 there is a matching marked turn. Each comparison retains the same six changes among cases with evidence. The event without a marked turn is in `no_audio/ped_e15/1`. Its event occurs at 594.25 s. The turn-based comparison omits it.

An exploratory search for the entire change sentence in any eligible user turn found five additional calls without a fired cue. In all five the change belongs to ST3 while the waypoint in ST2 is still active. Neither the stage report nor the runtime outcome records ST3 activation. They remain outside the 57. Four have later position samples. In the fifth, `no_vision/ped_m04/3`, the last sample at 500.7083 s precedes the change at 542.356 s. The supplementary column measuring progress toward the newly named place from turn end is hypothetical and never changes a grade.

## Reading the files

* [walks.csv](results/walks.csv) has one scored call per row. Read the three-character `requested`, `strict` and `published` fields as strings in ST1 to ST3 order. Preserve leading zeros. A family code groups equal original final names. `change_turns` lists matched transcript turn numbers separated by a vertical bar.
* [cohorts.csv](results/cohorts.csv) gives paired counts. Spoken and text columns describe only the published-only passes with inactive ST3 in that row. Groups may overlap.
* [weighted.csv](results/weighted.csv) reports raw counts and task-weighted rates. The seven speech-system subset excludes both reference baselines. The broader spoken group includes audio-only.
* [trajectories.csv](results/trajectories.csv) names the **last active** stop before and after the substitution. A switch to an earlier stage can therefore leave these names identical. Distances are in metres and times in seconds. Grade decisions use full precision before serialization. Blank distances or progress mean no usable sample.
* [sensitivity.csv](results/sensitivity.csv) reports paired transitions for alternative start times and restricted groups. [untriggered.csv](results/untriggered.csv) records the five separate early-change checks. The latter overlaps the trajectory table on one case. No simulated action, user outcome or official score was changed.
