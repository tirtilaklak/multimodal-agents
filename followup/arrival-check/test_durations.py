"""Cross-check the threshold table at transition points and reject inconsistent evidence."""
import csv
import io
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import durations as d
from boundaries import first_second


class Durations(unittest.TestCase):
    def test_thresholds(self):
        raw = d.render()
        self.assertEqual((HERE/'durations.csv').read_bytes(), raw)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        with (HERE/'results.csv').open(newline='') as f:
            for r in csv.DictReader(f):
                if r['start'] != 'cue' or r['metres'] != '6' or r['check'] == 'position':
                    continue
                cutoff = {'standing':0, '1s':1_000_000, '5s':5_000_000}[r['check']]
                match, = [x for x in rows if x['scope'] == r['scope'] and
                          int(x['min_us']) <= cutoff and (not x['max_us'] or cutoff <= int(x['max_us']))]
                for key in ('calls', 'new_only', 'both', 'old_only', 'neither'):
                    self.assertEqual(match[key], r[key])
        # A single visit at exactly the cutoff must be included, without interpolation.
        sample = {('x','cue',scope,6):(2,100, -2,100,-2,-2) for scope in ('leg','full')}
        self.assertEqual([r[0:2]+[r[4]] for r in d.durations(['x'],sample) if r[2]=='leg'],
                         [[0,100,1],[101,'',0]])

    def test_first_second(self):
        samples = [dict(t=i/10, x=6, z=0, state='stand') for i in range(11)]
        self.assertEqual(first_second(samples,(0,0),0,1),[0,1_000_000,900_000,1_000_000,11,100_000,1])
        for change in ({'t':.500001}, {'state':'walk'}, {'x':6.001}):
            damaged = samples.copy()
            damaged[5] = dict(samples[5], **change)
            with self.assertRaises(ValueError):
                first_second(damaged,(0,0),0,.25)

    def test_e03_and_all_restored(self):
        cases = d.data('followup/windows.csv')
        profiles = d.read_profiles((HERE/'profiles.csv').read_bytes(),cases)
        with (HERE/'continuity.csv').open(newline='') as f:
            rows = list(csv.DictReader(f))
        hits = {k for k,c in cases.items() if c['first_door_hit_s']}
        self.assertEqual({r['interaction_id'] for r in rows},hits)
        self.assertEqual(len(rows),8)
        self.assertEqual(sum(int(r['restored']) for r in rows),5)
        for r in rows:
            k = r['interaction_id']
            a = profiles[k,'cue','leg',6]
            b = profiles[k,'cue','full',6]
            self.assertEqual(d.micros(cases[k]['first_door_hit_s']),int(r['first_us']))
            self.assertEqual((int(r['samples']),int(r['max_gap_us']),int(r['proved_span_us'])),
                             (25,41700,1_000_000))
            self.assertEqual(int(r['before_span_us']), min(a[3],1_000_000))
            self.assertEqual(int(r['restored']),int(a[3]<1_000_000<=b[5]))
            self.assertEqual(int(r['restored']),int(int(r['first_us'])+1_000_000>=int(r['request_us'])))
        k = 'pedestrian/gpt_live/ped_e03/1'
        leg = profiles[k,'cue','leg',6]
        full = profiles[k,'cue','full',6]
        self.assertEqual(leg[2:4], (37_708_300,41_600))
        self.assertEqual(tuple(max(x,y) for x,y in zip(leg[2:4],full[4:])),(37_708_300,20_291_600))

    def test_changed_boundary(self):
        cases = d.data('followup/windows.csv')
        profiles = d.read_profiles((HERE/'profiles.csv').read_bytes(), cases)
        with (HERE/'boundaries.csv').open(newline='') as f:
            rows = list(csv.DictReader(f))
        for k, replacement in [('new_end_s','545.916701'), ('next_request_s','497.9167')]:
            damaged = [dict(rows[0], **{k: replacement})] + rows[1:]
            with self.assertRaises(ValueError):
                d.timelines(cases, profiles, damaged)

    def test_sample_window(self):
        raw = (HERE/'profiles.csv').read_text().replace('cue,leg,3,8002,333375000',
                                                      'cue,leg,3,8001,333375000', 1)
        with self.assertRaisesRegex(ValueError, 'Sample windows'):
            d.read_profiles(raw.encode(), d.data('followup/windows.csv'))


if __name__ == '__main__':
    unittest.main()
