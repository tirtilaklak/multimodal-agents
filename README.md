# Which Destination Counts?

**Scoring a Change of Plan in DuplexWorld-Omni**
[Musa Emin Ozdem](https://orcid.org/0009-0002-9130-9101) · ScienceToStartup · Technical report 1.0 · 28 December 2026

[NIH contributors to the paper](CREDITS.md)

**[Try a two-minute decision](https://sciencetostartup.com/research/tools/participate/navigation/)** Which walk reached the right door? This voluntary exercise uses a fictional case. Adults may try it once and keep their answer private.

**[How much does a pooled human score tell a navigation designer?](followup/arrival-check/panel/)** The source reports 89.2% agreement across five settings. Its 15 pedestrian tasks could account for eight to 15 credits. The four reviewers judged the source benchmark. Their votes cannot validate a new one-second stop rule.

**[What if the next request interrupts the clock?](followup/arrival-check/)** Requiring a one-second stop before the next request left three of eight credited arrivals. All five other stops continued through the request. One walker stopped at both doors.

[Read the paper](paper/paper.pdf) · [Compare six walks](https://sciencetostartup.com/research/multimodal-agents/demo/) · [Browse the data](https://huggingface.co/datasets/muse26/walking-destinations) · [Report DOI](https://doi.org/10.5281/zenodo.25740065) · [Cite](CITATION.cff)

In a simulated walk, a user asks for a shoe repair shop instead of a bookshop. The assistant acknowledges the change. The call ends. Measuring progress toward the bookshop gives the walk full credit. Measuring toward the shoe repair shop leaves the same walker short of halfway.

An engineer selecting examples of successful corrections has another option. The benchmark records whether the walker stood within six metres of the new door after the change. **All eight walks that earned that credit failed both task calculations.** Filtering for a task pass first removes every one.

**[New analysis · Can a lower progress cutoff recover the walks that reached the new door?](followup/decision/README.md)** · [Reproduce offline](followup/decision/check.py)

## Six walks where the destination changes the verdict

[Follow-up analysis and checks](followup/README.md) · [Companion essay](https://musaeminozdem.com/writing/the-bookshop-and-the-shoe-repair-shop)

OpenAI Codex agents prepared the follow-up for Musa Emin Ozdem. It has not had independent human review. The linked paper records the original contributions.

[Eight studies of agent evaluation](https://sciencetostartup.com/research/agent-evaluation/)

[SWE-CI](https://sciencetostartup.com/research/when-the-pass-count-holds/) · [SREGym](https://sciencetostartup.com/research/sre-incident-diagnosis/) · [RSIBench](https://sciencetostartup.com/research/recursive-self-improvement/) · [Ramsey checkpoints](https://sciencetostartup.com/research/scientific-discovery/) · [WebArena-Pro](https://sciencetostartup.com/research/computer-use/) · [DuplexWorld-Omni](https://sciencetostartup.com/research/multimodal-agents/) · [DivEMT and QE4PE](https://sciencetostartup.com/research/economically-valuable-knowledge-work/) · [MMLU-Pro debate](https://sciencetostartup.com/research/multi-agent-calibration/)

## The comparisons

The study covers 1,196 scored pedestrian interactions. It uses the original benchmark’s published allowance for partial progress. Only the choice of destination changes in the main comparison. The simulated trajectories, stage activation times, strict results and all other conditions stay fixed.

| Among the 57 recorded destination changes | Pass with recorded stop | Fail with recorded stop |
| --- | ---: | ---: |
| Pass with scripted stop | 7 | 1 |
| Fail with scripted stop | 5 | 44 |

The six switches span five task IDs. All six persist when measurement starts at the end of the matching spoken correction. In a separate exploratory check, raising the halfway cutoff to 55% gives six passes under each calculation, with no shared walk. Two equal totals would select entirely different examples.

The broader comparison asks when a task pass establishes completion. Of 96 published passes, 21 completed every strict stage. Of the other 75, 50 have an inactive final stage. Eleven of those 50 already contain a full earlier instruction naming the final place. One user later changes that request. See [the two telling examples](https://sciencetostartup.com/research/multimodal-agents/) and [how the counts were obtained](METHODS.md).

This is an exploratory audit of recorded calls. It measures selection under different scoring rules. It estimates neither real-world success nor the effect of changing an assistant.

## Try it without a network connection

With Python 3.11 or later, run these commands at the repository root.

```sh
python3 -IB tests/test_release.py
python3 -IB review/check_tables.py
```

The first checks the public ledgers. The second reproduces the threshold sweep, six decisions and leave-one-task-out net changes. Both use only the standard library. They test consistency, so they cannot establish whether a recorded position is correct.

To inspect a single decision, find `pedestrian/gpt_live/ped_e15/3` in [trajectories.csv](results/trajectories.csv). Divide 60.82288 by 215.85059 and subtract the result from one. Then use 178.16683 and 331.79766. The first calculation clears half. The second does not. The [source record](https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni/tree/a406fc73bb1ec599430eed0d20b59eb8ec7ff705/pedestrian/gpt_live/ped_e15/ped_e15_3) includes the raw observations and stage report.

## Rebuild from the public source

Use Python 3.11, Git with partial clone support and a connection to Hugging Face. The initial download reads selected archive ranges, five tables and small Git objects. No API key or model call is required. The [methods](METHODS.md) give versions, scope, error handling and expected transfer size.

```sh
python3.11 -m venv .work/venv
. .work/venv/bin/activate
python -m pip install -r requirements-audit.txt
python -B -m unittest discover -s tests -v
python -B src/analyze.py --fetch --out .work/replication
diff -r results .work/replication
python -B review/restart.py
python -B review/cue_check.py
python -B review/export.py
```

The last three commands reuse the verified local inputs. They restart both clocks directly from the archive records, compare all 57 door checks with the source rubric and recreate both public data tables in `.work/derived/`. Run with standard assertion checks enabled. The sample unit is an interaction, and tasks, endpoints and system labels repeat.

### Compare with the actual benchmark code

```sh
git init -q .work/upstream
git -C .work/upstream fetch --depth=1 --filter=blob:none https://github.com/duplexworld/duplexworld-benchmark.git 0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e
python -B review/replay.py .work/upstream
```

The replay reads the specific upstream file, checks its digest and applies the [proposed change](review/recorded-stop.patch) in a temporary directory. Six regression tests exercise the optional mode. It runs the pinned original and both modes of the extension on 124 archived records. This union contains the 75 additional passes and all 57 triggered changes, with eight in both groups. Default results must agree on all 124. The comparison checks full task decisions and the rounded progress field. It leaves the upstream checkout untouched.

The proposed flag `recorded_stop=True` is for fresh strict metrics. Its purpose is to compare two stop choices. Historical scores stay available. The upstream project decides whether to adopt this change.

### Check the recordings

The [listening index](review/listening.csv) identifies the source tracks, SHA-256 digests and 64 user-channel intervals. After the reproduction above, the following optional command retrieves the six tracks for changed decisions, checks them and writes short WAV windows locally. Allow about 170 MB of transfer. Use `--all` for the complete review, about 1.7 GB. The repository does not include recordings.

```sh
python -B review/listen.py --flips
```

The review used transcript timing to locate the simulator’s words. Hearing the recorded change corroborates the text. It does not prove that an assistant received or acted on it. The grade calculation requires no audio. The [untriggered matches](results/untriggered.csv) illustrate why one should check the user’s words before resuming a walk.

## Sources and scope

Bhosale and colleagues created [DuplexWorld-Omni](https://arxiv.org/abs/2612.14354v1). The [release](https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni/tree/a406fc73bb1ec599430eed0d20b59eb8ec7ff705) and [pedestrian grader](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/tools/paper_runs/paper_runs.py#L21-L78) are their work. The [separate change-of-mind test](https://github.com/duplexworld/duplexworld-benchmark/blob/0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e/omni/worlds/pedestrianworld/src/call/scoring.py#L296-L306) uses a standing position and a six-metre radius. This differs from both a task pass and a strict stage check. Please credit the source authors separately.

- [Methods, denominators and field definitions](METHODS.md)
- [Initial analysis plan](PROTOCOL.md), [trajectory checks](TRAJECTORY-PLAN.md) and [exploratory comparison](CHANGE-PLAN.md). These are design notes. Their digests identify the files and cannot certify the timing of discovery.
- [Related studies and evidence](related/Reading.md). This includes alternatives considered while choosing the study.
- [Report sources](paper/) and [BibTeX](paper/citation.bib). Compile with `tectonic paper.tex` from the paper directory. The archived PDF identifies the released rendering.
- [Release file checksums](SHA256SUMS) and [licensing](NOTICE.md).

Musa Emin Ozdem set the direction and commissioned the audit. Codex agents selected the comparison during analysis, inspected the records, implemented and checked the calculations, and drafted the report. This independent technical report has not undergone peer review.

**Collaboration.** If you maintain a navigation simulator, please open an issue with a public trace where a destination changes after movement begins. Include the correction time, positions, intended destination and the rule you would apply. The next question is whether choosing a different response improves arrival on a fresh continuation. Keep private recordings and identifying information out of public issues.

[Software license](LICENSE) · [Rights and attribution for other materials](NOTICE.md)

## Source check · 30 December 2026

The six selected tracks reproduce five upward crossings and one downward crossing of 50% progress when the destination changes. In E15, trial 3, progress falls from 71.8% to 46.3%.

[Original source](https://huggingface.co/datasets/CentificResearchLab/duplex-world-omni/tree/a406fc73bb1ec599430eed0d20b59eb8ec7ff705/pedestrian) · [Check the calculation](https://sciencetostartup.com/research/tools/evidence/#multimodal-agents) · [Study plan](https://sciencetostartup.com/research/tools/participate/protocol/)
