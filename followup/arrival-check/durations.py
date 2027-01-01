"""All thresholds for standing near the revised or original door after the cue."""
import csv
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check import data, read_profiles, require, table


def micros(value):
    exact = Decimal(str(value))*1_000_000
    require(exact == int(exact), 'Expected microsecond precision')
    return int(exact)


def timelines(cases, profiles, rows):
    """Check the eight independent timelines against the frozen summaries."""
    ids = {k for k, r in cases.items() if r['first_door_hit_s']}
    require(len(ids) == len(rows) == 8 and ids == {r['interaction_id'] for r in rows}, 'Credited walks')
    for r in rows:
        k = r['interaction_id']
        row = cases[k]
        boundary = micros(r['next_request_s'])
        full = profiles[k, 'cue', 'full', 6]
        leg = profiles[k, 'cue', 'leg', 6]
        require(micros(row['event_s']) < boundary, 'Request before cue')
        # In these eight walks, the longest new-door stop begins at the first hit.
        require(micros(row['first_door_hit_s']) == micros(r['new_start_s']), 'First hit')
        for col, door in enumerate(('old', 'new'), 2):
            start, end = r[door+'_start_s'], r[door+'_end_s']
            if not start and not end:
                require(full[col] < 0, 'Missing boundary')
                continue
            a, b = micros(start), micros(end)
            require(micros(row['event_s']) <= a < boundary and a <= b <= micros(row['last_sample_s']),
                    'Stop outside track or starts too late')
            require(b - a == full[col], 'Full duration')
            if b >= boundary:
                require(full[col+2] == b - a, 'Lost continuous stop')
                require(0 <= leg[col] < boundary - a <= leg[col] + 100_000, 'Before-request duration')
            else:
                require(leg[col] == b - a and full[col+2] < 0, 'Uninterrupted leg')


def durations(cases, profiles):
    spans = []
    for k in cases:
        leg = profiles[k, 'cue', 'leg', 6]
        full = profiles[k, 'cue', 'full', 6]
        for scope in ('leg', 'carry', 'full'):
            pair = (leg[2:4] if scope == 'leg' else full[2:4] if scope == 'full'
                    else tuple(max(leg[i], full[i+2]) for i in (2, 3)))
            spans.append((scope, *pair))
    # At a threshold equal to the observed duration, the visit still counts.
    starts = sorted({0} | {x+1 for _, a, b in spans for x in (a, b) if x >= 0})
    for i, start in enumerate(starts):
        end = starts[i+1]-1 if i+1 < len(starts) else ''
        for scope in ('leg', 'carry', 'full'):
            states = [(a>=start, b>=start) for s, a, b in spans if s==scope]
            yield [start, end, scope, len(states), states.count((False, True)), states.count((True, True)),
                   states.count((True, False)), states.count((False, False))]


def render():
    cases = data('followup/windows.csv')
    profiles = read_profiles((HERE/'profiles.csv').read_bytes(), cases)
    with (HERE/'boundaries.csv').open(newline='') as source:
        timelines(cases, profiles, list(csv.DictReader(source)))
    return table('min_us max_us scope calls new_only both old_only neither', durations(cases, profiles))


if __name__ == '__main__':
    if sys.argv[1:] == ['--print']:
        sys.stdout.buffer.write(render())
    elif sys.argv[1:] or render() != (HERE/'durations.csv').read_bytes():
        raise SystemExit('Check durations.csv. Use --print to inspect the calculation.')
    else:
        print('Verified eight timelines and all six-metre cue thresholds.')
