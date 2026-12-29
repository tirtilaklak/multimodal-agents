"""Independently rescore both destinations from raw positions on each clock. Run without -O."""
from pathlib import Path
import csv, gzip, json, yaml, tarfile, hashlib, math
from collections import Counter, defaultdict
study=Path(__file__).resolve().parents[1]
def load(fname):return {r["interaction_id"]:r for r in csv.DictReader((study/'results'/fname).open())}
records=load('trajectories.csv')
walks=load('walks.csv')
hashes=load('archive_sha256.csv')
def files(key):
    w=walks[key]
    fname="_".join(("pedestrian",w["system"],w["task"],w["task"],w["trial"]))
    tail=gzip.decompress((study/'.work'/'tails'/(fname+'.gz')).read_bytes())
    def get(n):
        i=tail.index(('record/'+n+'\x00').encode())
        size=tarfile.TarInfo.frombuf(tail[i:i+512],"utf-8","strict").size
        data=tail[i+512:i+512+size]
        assert hashlib.sha256(data).hexdigest()==hashes[key][n.split('.')[0]+'_sha256']
        return data
    return yaml.load(get('task.yaml'),Loader=getattr(yaml,"CSafeLoader", yaml.SafeLoader)),json.loads(get('stages.json')),[(r['t'],r['x'],r['z']) for r in map(json.loads,get('track.jsonl').splitlines())], list(map(json.loads,get('transcript.jsonl').splitlines()))
def main():
    checks=defaultdict(Counter)
    at=defaultdict(list)
    cuts=(.4,.45,.5,.55,.6,.75,.9)
    overlaps=[]
    for key,r in records.items():
        w=walks[key]
        t,s,track,turn=files(key)
        stages=s['stages']
        req=[i for i,g in enumerate(stages) if g['requested_t'] is not None]
        assert (w['requested'],w['strict'])==("".join(str(int(i in req)) for i in range(3)),"".join(str(int(g['passed']))for g in stages))
        last=req[-1]
        l=stages[last]
        orig=t['stages'][last]['stop']
        now=l['stop']
        xy={p['id']:p["stand"]['xz'] for p in t['places']}
        controls={x:(float(r[x]) if r[x] and now!=orig else None if not r[x] else l['requested_t']) for x in ['requested_s','event_s','change_start_s','change_end_s']}
        def grade(target,x,th):
            if x is None: return None
            pos=next((a[1:] for a in track if a[0]>=x),None)
            if pos is None: return False
            initial=math.dist(xy[target],pos)
            end=math.dist(xy[target],track[-1][1:])
            pct=max(0,1-end/initial) if initial>1 else 1.0
            if x==l['requested_t']:
                assert abs(float(r['progress' if target==orig else 'revised_progress'])-pct)<1e-8
            return len(req)>=2 and all(stages[i]['passed'] for i in req[:-1]) and (l['passed'] or pct>=th)
        assert grade(orig,l['requested_t'],.5)==(w['published']=='111')==bool(int(r['published']))
        assert grade(now,l['requested_t'],.5)==bool(int(r['revised_pass']))
        if not r['fired_change']:continue
        for x,z in controls.items():
            if z is None:continue
            for cut in ([.5] if x!='requested_s' else cuts):
                a,b=[grade(target,z,cut) for target in (orig,now)]
                checks[x,cut][int(a),int(b)]+=1
                if a!=b:at[x,cut].append((key,a,b))
                if cut==.5:
                    if x!='requested_s':assert b==bool(int(r[x[:-1]+'pass']))
                    if a!=bool(int(r['published'])):print('original vs restart',x,key,a)
                if x=='requested_s' and cut==.5 and a and b:overlaps.append((key,r['progress'],r['revised_progress'],r['last_stage'],r['fired_change']))
    assert checks["requested_s",.5] == {(1,1):7,(0,0):44,(1,0):1,(0,1):5}
    assert checks["requested_s",.55] == {(0,0):45,(1,0):6,(0,1):6}
    for name in controls:
        assert at[name,.5] == at["requested_s",.5]
    print(checks)
    for f in controls: print(f,at[f,.5])
    print('both',overlaps)
if __name__=='__main__':main()
