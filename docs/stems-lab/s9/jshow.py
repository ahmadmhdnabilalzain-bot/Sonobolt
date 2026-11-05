"""Judge stems in a dir against a mix; print compact line. usage: jshow.py MIX DIR [--asr A --off S] ; writes DIR/judge.json"""
import json,sys,time,argparse
from djai.lean.ears import stemcheck as C
ap=argparse.ArgumentParser();ap.add_argument('mix');ap.add_argument('dir');ap.add_argument('--asr');ap.add_argument('--off',type=float,default=0.);ap.add_argument('--tag',default='')
a=ap.parse_args();t=time.time()
r=C.check_files(a.mix,f'{a.dir}/drums.wav',f'{a.dir}/vocals.wav',f'{a.dir}/melody.wav',a.asr,a.off)
json.dump(r,open(f'{a.dir}/judge.json','w'),indent=1)
n=r['numbers'];lk=n['leak']
print(a.tag or a.dir,r['verdict'],r['score'],'%.0fs'%(time.time()-t))
for f in r['findings']:print('   ',f['code'],'sev',f['severity'],'conf',f['confidence'],'e',f['effective_severity'],{k:v for k,v in f['evidence'].items() if k.endswith('_db') or k=='chopped_share' or k=='gating_per_min'})
print('    leak',{k.replace('_in_','>'):v['re_stem_db'] for k,v in lk.items()},'ridge',n['ridge']['vocals_in_drums']['contrast_db'],'sust',n['drums_tonal']['sustained_db'],'pre',n['pre_echo']['rise_db'],'floor',n['vocal_floor']['floor_db'],'mhit',n['melody_hit_db'],'noise',n['musical_noise']['vocals']['spottiness_db'],'lag',n['alignment']['stem_lag'],'sum',n['sum']['residual_db'])
