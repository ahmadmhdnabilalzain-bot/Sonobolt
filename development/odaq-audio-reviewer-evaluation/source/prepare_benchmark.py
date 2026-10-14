"""Freeze rights, families and protocol before predictions; metadata only."""
import csv
import hashlib
import json
import math
from pathlib import Path
import re
from collections import defaultdict

ROOT=Path('/tmp/djai-odaq-quality-reference-20261014')
META=ROOT/'range-metadata-v2'
OUT=ROOT/'benchmark-frozen-v2'
assert not OUT.exists();OUT.mkdir()
digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
acquisition=json.loads((META/'RANGE-ACQUISITION.json').read_bytes())
for item in acquisition['extracted_metadata']:
    assert digest(META/item['saved_path'])==item['sha256']
with (META/'_detailed_license.csv').open(encoding='utf-8-sig',newline='') as stream:
    license_rows=list(csv.DictReader(stream,delimiter=';'))
licences={row['']:row for row in license_rows if row['license']}
assert len(licences)==len([row for row in license_rows if row['license']])
with (META/'ODAQ_results.csv').open(encoding='utf-8-sig',newline='') as stream:
    scores=list(csv.DictReader(stream))
assert len(scores)==6240
trials=sorted(set(row['item'] for row in scores))
assert len(trials)==30
audio_inventory={item['name']:item for item in acquisition['entries']}
assert len(audio_inventory)==len(acquisition['entries'])
rights=[]
included=[]
excluded=[]
family_domain={}
for trial in trials:
    method,body=trial.split('_',1)
    key=body+'.wav'
    assert key in licences,trial
    primary=licences[key]
    provenance=[primary]
    if method=='DE':
        prefix=re.sub(r'_LD\d+$','',body)
        provenance += [licences[prefix+'_FG.wav'],licences[prefix+'_BG.wav']]
        family='film:'+prefix.split('_remix')[0]
        domain='dialogue_mixture'
    else:
        family='music:'+primary['original file name'].strip()
        if not primary['original file name'].strip():
            family='music:'+body
        domain='music'
    family_domain[family]=domain
    license_urls=[]
    for original in provenance:
        found=re.findall(r'https?://creativecommons\.org/(?:licenses/[a-z-]+/[0-9.]+/|publicdomain/zero/1\.0/)',original['license'])
        assert found,original['']
        license_urls+=found
    eligible=all(re.fullmatch(r'https?://creativecommons\.org/(?:licenses/by/(?:2\.5|3\.0|4\.0)/|publicdomain/zero/1\.0/)',url) for url in license_urls)
    decision={'trial':trial,'method':method,'family':family,'domain':domain,
        'eligible_for_this_commercial_project_benchmark':bool(eligible),
        'license_urls':sorted(set(license_urls)),
        'reason':'All named source/mixture notices are CC BY or CC0' if eligible else 'Noncommercial or unadmitted item license; audio excluded',
        'provenance':[dict(row) for row in provenance]}
    rights.append(decision)
    selected=[row for row in scores if row['item']==trial]
    by_process=defaultdict(list)
    for row in selected:
        by_process[row['process']].append(row)
    assert len(by_process)==8 and len(selected)==8*26
    for process,ratings in sorted(by_process.items()):
        assert len(ratings)==26 and len({row['subject'] for row in ratings})==26
        conditions={row['condition'] for row in ratings}
        assert len(conditions)==1
        archive_name=f'ODAQ/ODAQ_listening_test/{trial}/{process}.wav'
        assert archive_name in audio_inventory,archive_name
        values=[float(row['score']) for row in ratings]
        assert all(math.isfinite(value) and 0<=value<=100 for value in values)
        identifier=hashlib.sha256(('ODAQ-v1|'+trial+'|'+process).encode()).hexdigest()[:24]
        item={'id':identifier,'trial':trial,'method':method,'family':family,'domain':domain,
            'condition':next(iter(conditions)),'process':process,'archive_name':archive_name,
            'archive_entry':audio_inventory[archive_name],
            'listeners':26,'subjective_scores':values,'subjective_mean':sum(values)/26,
            'eligible':bool(eligible)}
        (included if eligible else excluded).append(item)
assert len(included)==136 and len(excluded)==104
assert len({item['trial'] for item in included})==17
split={}
music_assigned=set()
for method in ('LP','PE','SH','TM','UN'):
    families=sorted({item['family'] for item in included if item['domain']=='music' and item['method']==method},
        key=lambda family:hashlib.sha256(('DJAI-ODAQ-family-method-balanced-v2|20261014|'+method+'|'+family).encode()).hexdigest())
    assert len(families)==2 and not (music_assigned&set(families))
    split[families[0]]='calibration';split[families[1]]='heldout'
    music_assigned.update(families)
assert len(music_assigned)==10
for domain in ('dialogue_mixture',):
    families=sorted({item['family'] for item in included if item['domain']==domain},
        key=lambda family:hashlib.sha256(('DJAI-ODAQ-family-v1|20261014|'+domain+'|'+family).encode()).hexdigest())
    assert len(families)>=4
    cutoff=len(families)//2
    split.update({family:'calibration' if index<cutoff else 'heldout' for index,family in enumerate(families)})
for item in included:
    item['split']=split[item['family']]
assert not ({item['family'] for item in included if item['split']=='calibration'} &
            {item['family'] for item in included if item['split']=='heldout'})
def save(name,value):
    (OUT/name).write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')
save('ITEM-RIGHTS.json',{'status':'item_notices_reviewed_audio_not_yet_admitted',
    'metadata_receipt_sha256':digest(META/'RANGE-ACQUISITION.json'),
    'license_disclaimer_sha256':digest(META/'_license_disclaimer.txt'),
    'detailed_license_sha256':digest(META/'_detailed_license.csv'),'trials':rights,
    'excluded_conditions':104,'included_conditions':136,'audio_extracted':False})
save('HUMAN-LABELS.json',{'scope':'Evaluator only; never supplied to blind scorer',
    'original_results_sha256':digest(META/'ODAQ_results.csv'),'clips':included,
    'excluded_ids':[item['id'] for item in excluded]})
blind=[{key:item[key] for key in ('id','archive_name','archive_entry')} for item in included]
save('BLIND-CLIP-INVENTORY.json',{'scope':'No human scores, split labels or fitted thresholds; descriptive archive names replaced when preparing audio packs',
    'clips':blind,'audio_admitted':False})
protocol={'schema':'djai.odaq-audiobox-technical-fidelity-protocol.v2',
    'status':'frozen_before_predictions_requires_root_audio_admission',
    'metadata_only':True,'whole_archive_md5_verified':False,'predictions_seen':False,
    'split_rule':'Within each music method, sort its two distinct licensed source families by SHA256(DJAI-ODAQ-family-method-balanced-v2|20261014|method|family); first calibration, second heldout. Film groups retain v1 deterministic domain hash split, two per side. Uses method/family metadata only, never quality scores.',
    'predecessor_protocol_sha256':digest(ROOT/'benchmark-frozen-v1/PROTOCOL-FREEZE.json'),
    'revision_reason':'Before any predictions, metadata-only v1 had no LP heldout or SH calibration coverage; v2 preserves v1 and balances all five music methods with whole disjoint source families.',
    'family_rule':'Music uses original recording filename; dialogue groups all excerpts/remixes from the same film/source title together',
    'families':split,'family_domains':{family:family_domain[family] for family in split},
    'counts':{domain:{part:sum(item['domain']==domain and item['split']==part for item in included)
        for part in ('calibration','heldout')} for domain in ('music','dialogue_mixture')},
    'primary_cases':'Heldout Q1-Q5 processed conditions only; exclude anchors/references from primary correlations',
    'secondary_cases':'Report all conditions and reference/anchor ordering separately, without replacing primary results',
    'raw_metric':'Audiobox PQ in published orientation, no sign reversal or threshold tuning from heldout labels',
    'window_rule':'For duration<=10 seconds use the full existing unpadded scorer window. Otherwise use full10second windows at starts0,10,... and final end-aligned window when needed; average raw PQ equally over those fixed windows. Record original duration, coverage and duplicate-frame overlap.',
    'statistics':['Signed Pearson, Spearman and Kendall correlations','Within-trial pairwise order agreement including all strict human-mean comparisons; report ties separately','Per-method and per-domain failures, counts and confidence intervals','2000 deterministic family-cluster bootstrap draws with seed20261014; undefined draws reported, not silently counted','Optional increasing isotonic calibration fitted on calibration Q1-Q5 only; heldout MAE reported separately from raw rank performance'],
    'failure_reporting':'List every reversed/tied strict human ordering with both raw scores and human means; separately identify pairs whose26-listener bootstrap difference95percent interval excludes0. No arbitrary expert-pass score.',
    'limits':['One technical fidelity axis; no DJ taste, cue/beat correctness, lyric detection or professional parity certification','Mono16k loses stereo and full-band information above8kHz','Small licensed subset loses both NC full-music sources and three NC dialogue mixtures','Family split protects this experiment, not unknown public-checkpoint pretraining overlap','Short unpadded windows differ from publisher partial padding; window averaging approximates full-clip judgement'],
    'rights_sha256':digest(OUT/'ITEM-RIGHTS.json'),'human_labels_sha256':digest(OUT/'HUMAN-LABELS.json'),
    'blind_inventory_sha256':digest(OUT/'BLIND-CLIP-INVENTORY.json'),
    'implementation_sha256':digest(Path(__file__)),'professional_qualified':False}
save('PROTOCOL-FREEZE.json',protocol)
print(json.dumps({'status':protocol['status'],'directory':str(OUT),'included':136,'excluded':104,
    'families':split,'counts':protocol['counts'],'protocol_sha256':digest(OUT/'PROTOCOL-FREEZE.json')},indent=2))
