from pathlib import Path
import hashlib,json
r=Path.cwd();p=r/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json';d=json.loads(p.read_bytes())
refs=[]
for name,size,sha in [('beat-this-final0-two-source-guard-qualification',52437,'4b442a5362b2ca91362c566b0c58e15a1feacd49c65d1df42e351b7a3304a659'),('beat-this-final0-musical-review',30294,'fbb6502261deaa4a789214762e6cc97f45e58786334c2076971fa9b5143d9bb3')]:
    q=r/'.runtime'/name/'QUALIFIED.json';b=q.read_bytes();assert (len(b),hashlib.sha256(b).hexdigest())==(size,sha)
    refs.append({'path':q.relative_to(r).as_posix(),'bytes':size,'sha256':sha})
v=d['final0_two_source_actual'];v['independent_qualification_pending']=False;v['qualifications']=refs
v['whole_owned_launch_copy']={'session':71822,'status':'actual_closed0'}
v['musical_metrics']=[{'performance':'00','decoder':'minimal','beat_f1':0.8235294117647058,'downbeat_f1':0.34285714285714286,'eightbar_pass':0,'eightbar_total':4},{'performance':'00','decoder':'dbn','beat_f1':0.5915492957746479,'downbeat_f1':0.5555555555555556,'eightbar_pass':0,'eightbar_total':4},{'performance':'01','decoder':'minimal','beat_f1':0.8791208791208791,'downbeat_f1':0.5454545454545454,'eightbar_pass':0,'eightbar_total':4},{'performance':'01','decoder':'dbn','beat_f1':0.8125,'downbeat_f1':0.4166666666666667,'eightbar_pass':0,'eightbar_total':4}]
v['model_loaded']=True;v['forward_passes']=2;v['confident_automatic_profiles']=0
v['musical_conclusion']='Every correspondingF1 improvesvsoriginalsmall0 butboth0/8completebarwindows; samecomposition training/development overlap; no phrase/nointro/naturalstemquality measurement/providerpromotion.'
d['public_connection_candidate']['status']='inactive source-only150root_and_audioCLEAR; copy58405actual0; auditcopy92939SSHtimeout retry45783pending; helper28234copy0; cloudpreflightpending'
d['public_connection_candidate']['disclosure_freeze']={'bytes':28019,'sha256':'7505f592314bc0df75c48106d5d2111f83f2cddca8a6f518652d6f6af2b753b4','rows':150,'cases':13}
d['public_connection_candidate']['scope']='ConstructedTEST percasegrant withgenuinefrom_launch/automaticbasicclosure; optionaldiscoveryUnavailable; realnativepreparation/render; no actualcontroller_worker subprocess or automaticeligibilityacceptance.'
d['current_numerical_job']={'status':'no numericaljob; mainmodel closedandqualified; nextpubliccontrol gate heldpending150cloudpreflight','session':None,'another_numeric_job_allowed':False}
d['next']='Close auditcopy45783, require150cloudpreflight0 beforeprivatepublic13controlguard. Preserve anyactualfailure. Independentbeatunit ambiguity research source-only underway. No merges.'
p.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8')
print('actual model record qualified; bars remain0/8; publicgate heldpendingfullpreflight')
