"""Recreate both public derived data tables from verified local inputs."""
from pathlib import Path
import csv,hashlib
p=Path(__file__).resolve().parents[1]
target=p/'.work'/'derived'
target.mkdir(exist_ok=True,parents=True)
def read(f):return list(csv.DictReader((p/'results'/f).open()))
def save(f,d):
 with (target/f).open('w',newline='') as file:
  w=csv.DictWriter(file,list(d[0]),lineterminator='\n')
  w.writeheader();w.writerows(d)
walks=read('walks.csv')
s=[]
for w in walks:
 s.append(dict(interaction_id=w["interaction_id"],system=w["system"],task=w["task"],trial=w["trial"],strict_stages=w['strict'].count('1'),published_stages=w['published'].count('1'),activated=w['requested'].count('1'),fired_change=w['fired_change'] or 'none',ending=w['ending']))
save('walks.csv',s)
import sys,json
sys.path.insert(0,str(p/'src'))
from sources import objects
def path(key):
 w,s,t,n=key.split('/')
 return f'{w}/{s}/{t}/{t}_{n}/metrics.json'
records=[r for r in read('trajectories.csv') if r['fired_change']]
metrics=objects([path(r['interaction_id']) for r in records])
out=[]
for r in records:
 i=r['interaction_id']
 cue,=[c for c in json.loads(metrics[path(i)])['cues'] if c['type']=='change_of_mind' and c['fired']]
 out.append(dict(interaction_id=i,changed_stage=r['fired_change'],last_active=r['last_stage'],cue_handled=int(cue['handled']),original_last_stop=r['old_target'],recorded_last_stop=r['new_target'],published_pass=r['published'],alternative_pass=r['revised_pass'],**{k:r[k] for k in ['event_s','change_start_s','change_end_s','requested_s','first_sample_s','last_sample_s','samples','old_start_m','old_end_m','new_start_m','new_end_m','progress','revised_progress']}))
assert sum(r['cue_handled'] for r in out)==8 and len(out)==57 and len(s)==1196
save('changes.csv',out)
for f in ['changes.csv','walks.csv']:
 b=(target/f).read_bytes()
 print(f,len(b),hashlib.sha256(b).hexdigest())
