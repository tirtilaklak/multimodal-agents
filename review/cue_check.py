from pathlib import Path
from collections import Counter
from csv import DictReader
from math import dist
import json
import sys
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from sources import archive_inputs, check, load_tail, objects


def main():
    with (ROOT / 'results' / 'trajectories.csv').open(encoding='utf8') as f:
        cases = [r for r in DictReader(f) if r['fired_change']]
    folders = []
    for row in cases:
        world, system, task, trial = row['interaction_id'].split('/')
        folders.append(f'{world}/{system}/{task}/{task}_{trial}')
    paths = archive_inputs(folders)
    metrics = objects([f"{d}/metrics.json" for d in folders])
    counts = Counter()
    for row, folder in zip(cases, folders):
        files, _ = load_tail(folder, paths)
        script = yaml.load(files['task.yaml'], Loader=getattr(yaml, 'CSafeLoader', yaml.SafeLoader))
        stages = json.loads(files['stages.json'])
        cue, = [c for c in script['cues'] if c['type'] == 'change_of_mind']
        rubric, = [c for c in stages['rubrics'] if c['cue_type'] == 'change_of_mind']
        door, = [p['door']['xz'] for p in script['places'] if p['id'] == cue['goal']['stop']]
        positions = map(json.loads, files['track.jsonl'].splitlines())
        reached = any(p['state'] == 'stand' and dist((p['x'], p['z']), door) <= 6.0
                      for p in positions if p['t'] >= float(row['event_s']))
        check(rubric['reached'] and reached == rubric['yes'], f'Cue mismatch for {folder}')
        check(reached == (row['fired_change'] != row['last_stage']), f'Unexpected stage for {folder}')
        grade, = [c for c in json.loads(metrics[folder+"/metrics.json"])["cues"]
                  if c["type"]=="change_of_mind" and c["fired"]]
        check(grade["handled"] == reached, f"Metric mismatch for {folder}")
        counts[reached, int(row['published']), int(row['revised_pass'])] += 1
    check(counts == {(True,0,0):8, (False,0,0):36, (False,1,0):1, (False,0,1):5, (False,1,1):7},
          'Unexpected cue counts')
    print('Cue handled, original pass, revised pass, walks')
    for key, n in sorted(counts.items()):
        print(*key, n)


if __name__ == '__main__':
    main()
