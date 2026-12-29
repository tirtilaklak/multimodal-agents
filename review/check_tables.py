"""Recount the main tables and figure values from the public ledgers. Standard library."""
from pathlib import Path
from collections import Counter
from csv import DictReader
from math import isclose
from statistics import mean

root = Path(__file__).resolve().parents[1]


def require(condition):
    if not condition:
        raise ValueError("Table check failed")


def read(name):
    with (root / name).open(encoding="utf-8") as f:
        return list(DictReader(f))


def main():
    walks = read("results/walks.csv")
    cases = read("results/trajectories.csv")
    listening = read("review/listening.csv")
    index = {r["interaction_id"]: r for r in walks}
    require(len(index) == len(walks) == 1196)
    fired = [r for r in cases if r["fired_change"]]
    require({r["interaction_id"] for r in fired} == {k for k,r in index.items() if r['fired_change']})
    require(len(fired) == 57 and len(cases) == 124)
    require(len({index[r['interaction_id']]['task'] for r in fired}) == 9)
    require(sum(int(r['change_matches']) for r in walks) == 63)
    require(Counter((bool(r['fired_change']), int(r['change_matches']) > 0) for r in walks
                    if r['change_script']) == {(True,True):56,(True,False):1,(False,True):5,(False,False):231})
    require(Counter((w["published"]=="111", w["strict"]=="111") for w in walks)
            == {(True,True):21,(True,False):75,(False,False):1100})
    require(sum(w["published"].count("1") for w in walks) == 736)
    require(sum(w["strict"].count("1") for w in walks) == 611)
    require(Counter(t["purpose"] for t in listening)=={"via":7,"switch":57})
    active = [r for r in fired if r["last_stage"] == r["fired_change"]]
    require(len(active)==49 and sum(int(r['samples'])>0 for r in active)==47)
    def regrade(t, key, cut):
        w = index[t["interaction_id"]]
        i = int(t["last_stage"][-1])-1
        if w['strict'][i] == '1':
            return i >= 1 and '0' not in w['strict'][:i]
        if not t[key]:
            return False
        p = "old" if key=="progress" else "new"
        a,b = float(t[p+"_start_m"]),float(t[p+"_end_m"])
        progress = 1 if a<=1 else max(0, 1-b/a)
        require(isclose(progress,float(t[key]),abs_tol=1e-7))
        return i>=1 and '0' not in w['strict'][:i] and progress>=cut
    for cut in (.4,.45,.5,.55,.6,.75,.9):
        pairs = Counter()
        for r in fired:
            left, right = (int(regrade(r,key,cut)) for key in ["progress","revised_progress"])
            if cut==.5:
                require((left,right)==(int(r['published']),int(r['revised_pass'])))
            pairs[(left,right)] += 1
        print("threshold",cut,"both, gained, lost, neither",*(pairs[i] for i in [(1,1),(0,1),(1,0),(0,0)]))
    flips = [r for r in fired if r["published"] != r["revised_pass"]]
    require(len(flips)==6 and {t["interaction_id"] for t in listening if int(t["decision_changed"])}==
            {r["interaction_id"] for r in flips})
    for r in flips:
        require(r['revised_pass']==r['event_pass']==r['change_start_pass']==r['change_end_pass'])
        print(r['interaction_id'], *(round(100*float(r[k]),1) for k in ('progress','revised_progress')))
    revised = {t['interaction_id']:int(t['revised_pass']) for t in fired}
    vals = [(w['system'],w['task'],revised.get(k,int(w['published']=='111'))) for k,w in index.items()]
    print('if changed only on the 57',sum(v for s,t,v in vals))
    print('equal labels, tasks and then recorded trials',100*mean(
        mean(mean(v for a,b,v in vals if a==s and b==t) for t in {b for a,b,v in vals if a==s})
        for s in {a for a,b,v in vals}))
    print('leave out one triggered task, net', sorted(sum(int(t['revised_pass'])-int(t['published'])
        for t in fired if index[t['interaction_id']]['task']!=exclude)
        for exclude in {index[t['interaction_id']]['task'] for t in fired}))


if __name__ == "__main__":
    main()
