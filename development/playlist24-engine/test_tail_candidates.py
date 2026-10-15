"""Independent V2 controls; target execution is cloud-only.

Compact actual02/05/09 fixtures preserve every field consumed by the selector.
The unchanged V1 test module supplies original04/06/10 and software fixtures.
Metadata is retained evidence, not decoded audio or musical acceptance.
"""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
import importlib.util

HERE=Path(__file__).resolve().parent

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

V=load('candidate_existing_v1_controls',HERE/'test_tail_transition.py')
C=load('candidate_actual_selector',HERE/'tail_transition.py')
ROLES=('source','drums','other','vocals')

ACTUAL={'2': {'frames': 5913600, 'rate': 44100, 'sha': '3755a6d72a3a271763c2f9e56d3985f7f4805977dd08b9703187022bef16bdf7', 'anchors': [4769856, 4858056, 4946256, 5034456, 5122656, 5210856, 5299056, 5387256, 5475456, 5563656, 5651856, 5739174, 5805324], 'rows': [[0.3401126171304338, [[0.3401126171304338, 1.2213168144226074, 4855851], [0.2419931286447495, 1.0275059938430786, 4833801], [0.12348729976119367, 0.5406997203826904, 4840416], [0.13781347918284914, 0.8695952296257019, 4855851]]], [0.33298334953829845, [[0.33298334953829845, 1.0995612144470215, 4899951], [0.23883212197457754, 1.0816961526870728, 4944051], [0.13029576889390185, 0.6094146966934204, 4869081], [0.10717779229698271, 0.647937536239624, 4933026]]], [0.3370548748625265, [[0.3370548748625265, 1.1591413021087646, 4977126], [0.1871143682980247, 1.0621521472930908, 5032251], [0.12877875077497014, 0.588898241519928, 4983741], [0.15626195227288542, 0.8901717662811279, 5001381]]], [0.349281390006593, [[0.349281390006593, 1.1257191896438599, 5098401], [0.23894007832517147, 1.1468064785003662, 5098401], [0.1523028392051758, 0.7517343759536743, 5060916], [0.13540397873978352, 0.8226442933082581, 5100606]]], [0.35331976774881, [[0.35331976774881, 1.1344560384750366, 5164551], [0.23669746386622037, 1.097951889038086, 5208651], [0.13872289732946472, 0.6054896712303162, 5149116], [0.1590790245532394, 0.8717246055603027, 5204241]]], [0.3427296504710746, [[0.3427296504710746, 1.127381682395935, 5252751], [0.23898167382333424, 1.136025309562683, 5296851], [0.13290086054814326, 0.6560786366462708, 5215266], [0.1144885716997128, 0.6576998233795166, 5285826]]], [0.3409982189155222, [[0.3409982189155222, 1.2006551027297974, 5329926], [0.23677594909167124, 0.8905720114707947, 5340951], [0.12898496154721784, 0.6130082011222839, 5374026], [0.11542810176236003, 1.1038156747817993, 5360796]]], [0.35396641894788955, [[0.35396641894788955, 1.1139845848083496, 5451201], [0.23949766313139798, 1.3125759363174438, 5473251], [0.14903170438595822, 0.6912965774536133, 5462226], [0.15406555336233566, 0.7637315988540649, 5404896]]], [0.3394506973284327, [[0.3394506973284327, 1.1028980016708374, 5561451], [0.23963970229769616, 0.9890010356903076, 5561451], [0.13694953405784135, 0.6103839874267578, 5557041], [0.12593999141706486, 0.7499996423721313, 5552631]]], [0.33768892648988225, [[0.33768892648988225, 1.097805142402649, 5605551], [0.23989680334308383, 1.1405061483383179, 5649651], [0.1370050133276902, 0.6468079090118408, 5601141], [0.10974517870518824, 0.6143962144851685, 5605551]]], [0.321795456653221, [[0.321795456653221, 1.1065037250518799, 5682726], [0.2098313532574817, 0.9506586194038391, 5693751], [0.14102422609056342, 0.6069324612617493, 5726826], [0.08691040558297077, 0.5663082599639893, 5715801]]], [0.061855937663868536, [[0.061855937663868536, 0.5496973991394043, 5750199], [6.86120419979411e-05, 0.0009965294739231467, 5747994], [0.04017916694353051, 0.4253990650177002, 5750199], [0.041972439659596496, 0.2984321415424347, 5741379]]], [0.0019423321563390506, [[0.0019423321563390506, 0.0224715955555439, 5809734], [4.687683818318837e-06, 7.631090556969866e-05, 5807529], [0.0009460274178563399, 0.010718694888055325, 5809734], [0.0014548438304775161, 0.015832167118787766, 5818554]]]], 'offsets': [0, 88200, 176400, 264600, 352800, 441000, 529200, 617400, 704718], 'old_selection': {'entry_frame': 5739174, 'previous_bar_frame': 5651856, 'fade_onset_frame': 5739174, 'fade_confirmation': 'one_complete_interval_plus_EOF_partial_at_least_400ms'}}, '5': {'frames': 10715584, 'rate': 44100, 'sha': '214b5b6698b10ba1dd16acdd354bb3394abab767f26e4f19c6627283ca6a473d', 'anchors': [9323622, 9421524, 9519426, 9617328, 9715230, 9813132, 9911034, 10008936, 10106838, 10205622, 10303524, 10401426, 10474632], 'rows': [[0.3891233659969772, [[0.3891233659969772, 1.2470109462738037, 9358902], [0.12833734899937993, 0.9157677888870239, 9396387], [0.10861554337681409, 0.47261881828308105, 9403002], [0.23829129760171563, 0.9935511350631714, 9358902]]], [0.40609576126315405, [[0.40609576126315405, 1.2474792003631592, 9494289], [0.14084615147668952, 0.9762225151062012, 9494289], [0.09887771675533023, 0.38988298177719116, 9450189], [0.27962579405126864, 0.8793712258338928, 9461214]]], [0.3787222470943127, [[0.3787222470943127, 1.2319464683532715, 9554706], [0.155790885515586, 1.0060683488845825, 9543681], [0.1057863348727525, 0.5171197652816772, 9594396], [0.2142569754832353, 0.9803849458694458, 9605421]]], [0.4045225159438543, [[0.4045225159438543, 1.2524619102478027, 9690093], [0.14996471796182542, 0.9767364263534546, 9690093], [0.08657813371205865, 0.4175662398338318, 9619533], [0.2574835482399572, 0.8271997570991516, 9663633]]], [0.41624425035554674, [[0.41624425035554674, 1.1976397037506104, 9801225], [0.15570766706934241, 0.9516676068305969, 9787995], [0.1098877397546567, 0.4808107018470764, 9726255], [0.25942222585745617, 0.8762030601501465, 9776970]]], [0.408071140503678, [[0.408071140503678, 1.211472511291504, 9885897], [0.12867240488360565, 0.8638331294059753, 9885897], [0.10709372374627785, 0.5265740156173706, 9899127], [0.3137826182803693, 0.9693620204925537, 9861642]]], [0.38304923413490205, [[0.38304923413490205, 1.2350393533706665, 9983799], [0.14870514450122335, 0.93098384141922, 9983799], [0.10449381821000056, 0.5048214197158813, 9933084], [0.1991204185100289, 0.8971532583236694, 9994824]]], [0.40915383845897924, [[0.40915383845897924, 1.1994242668151855, 10081701], [0.13723738969142277, 0.8396556973457336, 10081701], [0.11366687993857595, 0.49717873334884644, 10059651], [0.2518394537922305, 0.7954597473144531, 10083906]]], [0.38863298185295786, [[0.38863298185295786, 1.1953635215759277, 10155348], [0.13164887741033743, 0.882035493850708, 10142118], [0.11855264048301664, 0.5120903253555298, 10157553], [0.22455948075404364, 0.7633131742477417, 10166373]]], [0.38346818204411276, [[0.38346818204411276, 1.2566845417022705, 10278387], [0.13422251754531653, 1.0664756298065186, 10278387], [0.11577697329253327, 0.4851749539375305, 10247517], [0.2579105225990888, 0.7844821810722351, 10287207]]], [0.4202622362654258, [[0.4202622362654258, 1.2198518514633179, 10338804], [0.1732975114870589, 1.0252008438110352, 10376289], [0.10666365131256983, 0.5036455392837524, 10341009], [0.26779414259450446, 0.8349653482437134, 10365264]]], [0.11855321139287814, [[0.11855321139287814, 0.9742400646209717, 10414656], [0.030875038438252587, 0.2919287085533142, 10412451], [0.04269098905769881, 0.292447030544281, 10434501], [0.09708240098930776, 0.7702752351760864, 10403631]]], [0.001822714209146822, [[0.001822714209146822, 0.027791768312454224, 10487862], [7.908795076791229e-05, 0.0010463990038260818, 10490067], [0.0018074460117561573, 0.026762181892991066, 10487862], [6.375113257884027e-05, 0.0015848161419853568, 10490067]]]], 'offsets': [0, 97902, 195804, 294588, 391608, 489510, 588294, 686196, 784098], 'old_selection': {'entry_frame': 10401426, 'previous_bar_frame': 10303524, 'fade_onset_frame': 10401426, 'fade_confirmation': 'one_complete_interval_plus_EOF_partial_at_least_400ms'}}, '9': {'frames': 11544576, 'rate': 44100, 'sha': '950f59fa99d9fc19105a0a8e397217daef2dff2ae6a92ef3955101d38d5573c0', 'anchors': [9972774, 10083906, 10195038, 10307052, 10418184, 10529316, 10641330, 10752462, 10863594, 10974726, 11086740, 11197872, 11309004], 'rows': [[0.2264145212950304, [[0.2264145212950304, 0.9689013957977295, 10041129], [0.1441167571733327, 0.9846483469009399, 10041129], [0.0013820684139873721, 0.024395179003477097, 10014669], [0.10355887663677389, 0.4427226185798645, 10071999]]], [0.22053136483248031, [[0.22053136483248031, 0.9071429967880249, 10125801], [0.14611323110016947, 0.9494614601135254, 10152261], [0.001369353080474138, 0.022961072623729706, 10125801], [0.10207875666690747, 0.39072996377944946, 10163286]]], [0.20867686098898114, [[0.20867686098898114, 0.9915258288383484, 10236933], [0.15062000368723577, 0.9196041822433472, 10263393], [0.005234743069017088, 0.0625276193022728, 10236933], [0.058717609636447246, 0.3709273338317871, 10294263]]], [0.2182191767987254, [[0.2182191767987254, 0.9938367605209351, 10375407], [0.14347778353992352, 0.9450400471687317, 10375407], [0.005242594093221236, 0.06879375129938126, 10417302], [0.10394681394932097, 0.380778431892395, 10320282]]], [0.2083550011205343, [[0.2083550011205343, 0.9329627752304077, 10460079], [0.14512235219622005, 0.8666567206382751, 10486539], [0.006284281250094353, 0.051450472325086594, 10460079], [0.07066413192812673, 0.35267311334609985, 10515204]]], [0.2244081942869914, [[0.2244081942869914, 0.9471946954727173, 10571211], [0.14801251894480058, 0.9441180229187012, 10639566], [0.005697336791772688, 0.05932396650314331, 10571211], [0.11218519572387603, 0.389041006565094, 10621926]]], [0.20536306527648907, [[0.20536306527648907, 0.8876936435699463, 10751580], [0.14675300412443906, 0.8854068517684937, 10709685], [0.006237479394302882, 0.048225123435258865, 10751580], [0.05757929706173167, 0.28376126289367676, 10738350]]], [0.20187388334011053, [[0.20187388334011053, 0.8836828470230103, 10820817], [0.13684543548193304, 0.8078505992889404, 10820817], [0.0041288381818809505, 0.052791062742471695, 10794357], [0.08691640674013032, 0.3587493300437927, 10845072]]], [0.16017297793925178, [[0.16017297793925178, 0.7205826044082642, 10905489], [0.10883776216811918, 0.6980735659599304, 10931949], [0.0037057087988820376, 0.030924029648303986, 10905489], [0.06409966671281218, 0.2912108302116394, 10868004]]], [0.09942629827537078, [[0.09942629827537078, 0.48785400390625, 11016621], [0.07075394623606565, 0.45864829421043396, 11016621], [0.0014382479975512939, 0.019008416682481766, 11084976], [0.03677349161671845, 0.16098088026046753, 10992366]]], [0.06827128853969301, [[0.06827128853969301, 0.29771870374679565, 11126430], [0.03263888777157929, 0.22549167275428772, 11113200], [0.04814259177128572, 0.23640558123588562, 11152890], [0.018146599145635964, 0.09093346446752548, 11088945]]], [0.07122863703424694, [[0.07122863703424694, 0.2792423367500305, 11235357], [0.009203274801225654, 0.0766196921467781, 11224332], [0.06956076281761679, 0.2721961736679077, 11235357], [0.004658873515921743, 0.0361272394657135, 11204487]]], [0.026568650849080097, [[0.026568650849080097, 0.2384035438299179, 11331054], [0.000872943513310562, 0.021298853680491447, 11328849], [0.026495444455344887, 0.23773586750030518, 11331054], [0.000193323760304858, 0.0022936584427952766, 11315619]]]], 'offsets': [0, 111132, 222264, 333396, 445410, 556542, 667674, 779688, 890820], 'old_selection': {'entry_frame': 10974726, 'previous_bar_frame': 10863594, 'fade_onset_frame': 10974726, 'fade_confirmation': 'two_complete_intervals'}}}


def actual(order):
    if order in (4,6,10):return V.actual(order)
    row=copy.deepcopy(ACTUAL[str(order)]);anchors=row['anchors']
    def role_values(values):
        return {role:dict(zip(('rms','sample_peak','strongest_50ms_RMS_rise_frame'),value),
            rise_is_not_phonation_or_phrase_truth=True) for role,value in zip(ROLES,values)}
    bars=[dict(start_frame=a,end_frame=b,source_rms=values[0],roles=role_values(values[1]))
        for a,b,values in zip(anchors,anchors[1:],row['rows'][:-1])]
    frames=row['frames']-anchors[-1];values=row['rows'][-1]
    partial=dict(start_frame=anchors[-1],end_frame=row['frames'],frames=frames,
        duration_seconds=frames/row['rate'],status='measured' if frames else 'empty_at_observed_EOF',
        is_complete_observed_bar=False,source_rms=values[0],roles=role_values(values[1]))
    report=dict(schema='observed-tail-bar-energy-v1',status='tail_analysis_complete',
        source_frames=row['frames'],rate=row['rate'],original_vocal_stem_PCM_sha256=row['sha'],
        observed_downbeats_frames=anchors,bars=bars,terminal_partial=partial,
        selection_is_not_phrase_classification=True)
    return report,row['offsets']


def select(report,offsets,**changes):
    kwargs=V.arguments(report,offsets);kwargs.update(changes)
    return C.select_tail_candidates(report,offsets[-1],**kwargs)


def assert_contract(result):
    assert result['policy']=='terminal_event_two_roles_v2'
    assert type(result['policy_version']) is int and result['policy_version']==2
    assert result['physical_fade_onset_established'] is False
    assert result['selection_is_not_phrase_classification'] is True
    assert result['global_constant_BPM_used'] is False
    assert result['explicit_diagnostic_override'] is False
    assert result['complete_original_tail_fits_bed'] is True
    assert result['musical_acceptance'] is result['professional_qualified'] is False


def test_old02_and05_keep_original_entry_before_short_next_interval():
    for n,previous,entry in ((2,5651856,5739174),(5,10303524,10401426)):
        report,offsets=actual(n);before=copy.deepcopy(report)
        result=select(report,offsets);assert_contract(result)
        expected=ACTUAL[str(n)]['old_selection']
        assert result['entry_frame']==entry==expected['entry_frame']
        assert result['previous_bar_frame']==previous==expected['previous_bar_frame']
        assert result['terminal_decline_event_frame']==entry
        assert result['fade_confirmation']==expected['fade_confirmation']
        assert result['terminal_decline_event_role']=='bed_entry'
        assert result['candidate_ledger']==[dict(event_role='bed_entry',entry_frame=entry,
            previous_bar_frame=previous,status='selected',refusal_reason=None)]
        assert result['selection_reason']=='earliest_terminal_decline_is_bed_entry_after_preceding_observed_transition'
        assert report==before


def test_old09_keeps_original_pair_as_preferred_event_entry():
    report,offsets=actual(9);result=select(report,offsets);assert_contract(result)
    assert result['entry_frame']==10974726 and result['previous_bar_frame']==10863594
    assert result['terminal_decline_event_frame']==10974726
    assert result['terminal_decline_event_role']=='bed_entry'
    assert result['fade_confirmation']=='two_complete_intervals'
    assert len(result['candidate_ledger'])==1 and result['candidate_ledger'][0]['status']=='selected'


def test_actual10_uses_same_event_next_entry_only_after_original_entry_fit_refuses():
    report,offsets=actual(10);before=copy.deepcopy(report)
    result=select(report,offsets);assert_contract(result)
    assert result['terminal_decline_event_frame']==9546768
    assert result['previous_bar_frame']==9546768 and result['entry_frame']==9651726
    assert result['terminal_decline_event_role']=='transition_start'
    assert result['candidate_ledger']==[
        dict(event_role='bed_entry',entry_frame=9546768,previous_bar_frame=9442692,
            status='refused',refusal_reason='tail_transition_earliest_pair_does_not_fit_complete_original_tail'),
        dict(event_role='transition_start',entry_frame=9651726,previous_bar_frame=9546768,
            status='selected',refusal_reason=None)]
    assert result['selection_reason']=='earliest_terminal_decline_starts_transition_next_observed_bed_entry'
    assert result['end_fade_frames']==4410 and result['end_fade_start_frame']==10485216
    assert result['end_fade_start_frame']>=report['source_frames'] and report==before


def test_original04_and06_remain_refused_without_later_search_or_EOF_anchor():
    for n,reason in ((4,'tail_candidates_earliest_event_both_roles_refused'),
            (6,'tail_transition_no_supported_terminal_decline_or_energetic_tail')):
        report,offsets=actual(n);before=copy.deepcopy(report)
        with pytest.raises(ValueError,match=reason):select(report,offsets)
        assert report==before


def test_primary_width_failure_can_use_only_same_event_as_transition_start():
    report,offsets=V.synthetic();before=copy.deepcopy(report)
    anchors=report['observed_downbeats_frames']
    anchors[4:]=[x-1000 for x in anchors[4:]]
    report['source_frames']-=1000
    for i,bar in enumerate(report['bars']):bar.update(start_frame=anchors[i],end_frame=anchors[i+1])
    report['terminal_partial'].update(start_frame=anchors[-1],end_frame=report['source_frames'])
    result=select(report,offsets);assert_contract(result)
    assert result['terminal_decline_event_frame']==15000
    assert result['previous_bar_frame']==15000 and result['entry_frame']==19000
    assert result['candidate_ledger'][0]['refusal_reason']=='tail_transition_bed_or_transition_bar_geometry_mismatch'
    assert [x['event_role'] for x in result['candidate_ledger']]==['bed_entry','transition_start']
    assert report['bars'][0]==before['bars'][0]


def test_both_first_event_roles_refuse_even_when_later_qualifying_event_would_fit():
    report,offsets=V.synthetic([1.,1.]+[.5**i for i in range(1,11)],partial_level=.5**11)
    assert 12000+offsets[-1]<report['source_frames']<20000+offsets[-1]
    before=copy.deepcopy(report)
    with pytest.raises(ValueError,match='tail_candidates_earliest_event_both_roles_refused'):
        select(report,offsets)
    assert report==before


def test_bindings_full_evidence_and_EOF_clock_stay_required_without_mutating_input():
    report,offsets=V.synthetic();before=copy.deepcopy(report)
    for key,value in [('expected_source_frames',report['source_frames']+1),('expected_rate',44100),
            ('expected_vocal_pcm_sha256','b'*64),
            ('expected_observed_downbeats_frames',report['observed_downbeats_frames'][:-1])]:
        with pytest.raises(ValueError):select(report,offsets,**{key:value})
    for mutate in (lambda x:x['terminal_partial'].update(frames=1999),
            lambda x:x['terminal_partial']['roles']['vocals'].update(rms=float('nan')),
            lambda x:x['bars'][0]['roles']['other'].update(sample_peak=-1),
            lambda x:x['terminal_partial'].update(is_complete_observed_bar=True)):
        bad=copy.deepcopy(report);mutate(bad)
        with pytest.raises(ValueError):select(bad,offsets)
    assert report==before


def test_energetic_fallback_preserves_v1_geometry_but_has_no_fabricated_decline_event():
    report,offsets=V.synthetic([1.]*7,partial_level=1.)
    result=select(report,offsets);prior=V.select(report,offsets);assert_contract(result)
    for field in ('entry_frame','previous_bar_frame','end_fade_frames','end_fade_start_frame'):
        assert result[field]==prior[field]
    assert result['entry_frame']==28000 and result['previous_bar_frame']==24000
    assert result['terminal_decline_event_frame'] is result['terminal_decline_event_role'] is None
    assert result['candidate_ledger']==[dict(event_role=None,entry_frame=28000,
        previous_bar_frame=24000,status='selected',refusal_reason=None)]



def test_renderer_default_and_v1_remain_separate_v2_actual_bindings_once_before_master(tmp_path,monkeypatch):
    import djai.quality as Q
    B=load('candidates_wiring_generic_controls',HERE/'test_runner.py');D=B.D
    actual_outro=load('candidates_wiring_outro',HERE.parent/'mvsep-outro-loop/runner.py')
    with pytest.raises(ValueError,match='unsupported_explicit_tail_policy'):
        D.render_saved({},tmp_path/'invalid',tail_policy='unowned_policy')
    assert not (tmp_path/'invalid').exists()
    for mode in ('legacy','terminal_transition','terminal_candidates'):
        with monkeypatch.context() as patch:
            scenario=tmp_path/mode;scenario.mkdir()
            job,arrays,state=B.render_seam(scenario,patch)
            events=[];captured=[];legacy_calls=[];original_load=D.load_adapter
            def adapter(repo,name):
                module=original_load(repo,name)
                if name!='mvsep-outro-loop':return module
                choose=module.select_tail_entry
                def legacy(*args):
                    legacy_calls.append(True);return choose(*args)
                return SimpleNamespace(analyze_tail=module.analyze_tail,select_tail_entry=legacy,
                    assemble_outro=module.assemble_outro,pcm_hash=actual_outro.pcm_hash)
            patch.setattr(D,'load_adapter',adapter)
            def helper(selected_mode,report,bed_frames,**kwargs):
                assert mode==selected_mode and state['masters']==[]
                assert report=={'software_seam':True} and bed_frames==705600
                assert kwargs==dict(bed_bar_offsets_frames=list(range(0,705601,88200)),
                    maximum_end_fade_frames=4410,expected_source_frames=len(arrays['source']),
                    expected_rate=44100,expected_vocal_pcm_sha256=actual_outro.pcm_hash(arrays['vocals']),
                    expected_observed_downbeats_frames=list(range(0,1058401,88200)))
                captured.append(kwargs);events.append('helper')
                tag,version=(('terminal_event_two_roles_v2',2) if mode=='terminal_candidates'
                    else ('terminal_transition_event_roles_v1',1))
                return dict(state['selection'],policy=tag,policy_version=version)
            patch.setattr(D,'load_tail_transition',lambda repo:SimpleNamespace(
                select_tail_transition=lambda *a,**kw:helper('terminal_transition',*a,**kw),
                select_tail_candidates=lambda *a,**kw:helper('terminal_candidates',*a,**kw)))
            master=Q.master_peak_copy
            def once(*args,**kwargs):
                assert len(captured)==int(mode!='legacy');events.append('master')
                return master(*args,**kwargs)
            patch.setattr(Q,'master_peak_copy',once)
            result=(D.render_saved(job,scenario/'render') if mode=='legacy' else
                D.render_saved(job,scenario/'render',tail_policy=mode))
            assert result['tail_policy']==mode and len(state['masters'])==1
            assert events==(['master'] if mode=='legacy' else ['helper','master'])
            assert len(legacy_calls)==int(mode=='legacy')
            assert result['musical_acceptance'] is result['professional_audio_review_passed'] is False


def test_batch_v2_requires_matching_mode_tag_and_exact_integer_version_without_changing_defaults(tmp_path,monkeypatch):
    B=load('candidates_wiring_batch_controls',HERE/'test_batch_render.py');M=B.B
    with pytest.raises(ValueError,match='unsupported_explicit_tail_policy'):
        M.run(tmp_path/'none',tmp_path/'none.json',tmp_path/'invalid',1,tail_policy='unowned_policy')
    variants=('legacy','v1_no_version','missing_mode','wrong_mode','missing_tag','wrong_tag',
        'missing_version','bool_version','wrong_version','valid_v2')
    for variant in variants:
        with monkeypatch.context() as patch:
            scenario=tmp_path/variant;scenario.mkdir()
            artifact,original,pins,rows=B.prepare(scenario,patch);calls=[]
            mode=('legacy' if variant=='legacy' else 'terminal_transition'
                if variant=='v1_no_version' else 'terminal_candidates')
            def guard(arguments):
                calls.append(arguments)
                if arguments[0].endswith('/launch.py'):
                    analysis=Path(B.argument(arguments,'--work-root'));analysis.mkdir()
                    (analysis/'PRIVATE-ANALYZED-RENDER-JOB.json').write_text('{}',encoding='utf-8')
                    return 0
                if mode=='legacy':assert '--tail-policy' not in arguments
                else:assert B.argument(arguments,'--tail-policy')==mode
                export=B.write_synthetic_render(arguments)
                report=json.loads((export/'RESULT.json').read_bytes())
                if mode!='legacy':
                    report['tail_policy']=mode
                    report['outro_selection']={'policy':('terminal_transition_event_roles_v1'
                        if mode=='terminal_transition' else 'terminal_event_two_roles_v2')}
                    if mode=='terminal_candidates':report['outro_selection']['policy_version']=2
                if variant=='missing_mode':report.pop('tail_policy',None)
                if variant=='wrong_mode':report['tail_policy']='legacy'
                if variant=='missing_tag':report['outro_selection'].pop('policy')
                if variant=='wrong_tag':report['outro_selection']['policy']='unowned_policy'
                if variant=='missing_version':report['outro_selection'].pop('policy_version')
                if variant=='bool_version':report['outro_selection']['policy_version']=True
                if variant=='wrong_version':report['outro_selection']['policy_version']=1
                (export/'RESULT.json').write_text(json.dumps(report),encoding='utf-8')
                return 0
            patch.setattr(M,'guarded',guard);output=scenario/'output'
            result=(M.run(artifact,pins,output,1) if mode=='legacy' else
                M.run(artifact,pins,output,1,tail_policy=mode))
            admitted=variant in ('legacy','v1_no_version','valid_v2')
            assert len(calls)==2 and result['engineering_candidates']==int(admitted)
            assert result['refused_tracks']==int(not admitted)
            assert (output/'verified-candidates/01/RESULT.json').exists()==admitted
            assert result['tail_policy']==mode
            assert result['musical_acceptance'] is result['professional_qualified'] is False
