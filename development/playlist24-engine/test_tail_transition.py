"""Independent opt-in transition-role controls; cloud-only target execution.

ACTUAL stores the original retained04/06/10 JSON values without audio decoding.
Synthetic energy reports are labeled software fixtures, never natural bar truth.
"""
import copy
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


HERE=Path(__file__).resolve().parent
T=load('independent_tail_transition',HERE/'tail_transition.py')

ACTUAL={'4': {'tail': {'bars': [{'end_frame': 8506890, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1412247196874248, 'sample_peak': 0.5278213024139404, 'strongest_50ms_RMS_rise_frame': 8504685}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.052645414222695766, 'sample_peak': 0.35071519017219543, 'strongest_50ms_RMS_rise_frame': 8451765}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1983906857793772, 'sample_peak': 0.6475338935852051, 'strongest_50ms_RMS_rise_frame': 8449560}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.05799589134073916, 'sample_peak': 0.35395973920822144, 'strongest_50ms_RMS_rise_frame': 8473815}}, 'source_rms': 0.1983906857793772, 'start_frame': 8418690}, {'end_frame': 8595090, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.14419224661715246, 'sample_peak': 0.5526328086853027, 'strongest_50ms_RMS_rise_frame': 8548785}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.046820073281390984, 'sample_peak': 0.31243249773979187, 'strongest_50ms_RMS_rise_frame': 8584065}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1940913192118131, 'sample_peak': 0.5526531338691711, 'strongest_50ms_RMS_rise_frame': 8537760}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06078039886448141, 'sample_peak': 0.39998412132263184, 'strongest_50ms_RMS_rise_frame': 8562015}}, 'source_rms': 0.1940913192118131, 'start_frame': 8506890}, {'end_frame': 8683290, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13701681401983842, 'sample_peak': 0.5182396173477173, 'strongest_50ms_RMS_rise_frame': 8681085}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.05168373857516812, 'sample_peak': 0.3398863971233368, 'strongest_50ms_RMS_rise_frame': 8650215}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.20110946455549672, 'sample_peak': 0.5609579086303711, 'strongest_50ms_RMS_rise_frame': 8659035}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06050525393701245, 'sample_peak': 0.3116215467453003, 'strongest_50ms_RMS_rise_frame': 8617140}}, 'source_rms': 0.20110946455549672, 'start_frame': 8595090}, {'end_frame': 8727390, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1338692235344437, 'sample_peak': 0.5470867156982422, 'strongest_50ms_RMS_rise_frame': 8725185}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04794386113116109, 'sample_peak': 0.269799143075943, 'strongest_50ms_RMS_rise_frame': 8716365}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.20182745869368782, 'sample_peak': 0.5420032739639282, 'strongest_50ms_RMS_rise_frame': 8725185}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.08451445046460847, 'sample_peak': 0.33511024713516235, 'strongest_50ms_RMS_rise_frame': 8689905}}, 'source_rms': 0.20182745869368782, 'start_frame': 8683290}, {'end_frame': 8771490, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13271194228058647, 'sample_peak': 0.5378330945968628, 'strongest_50ms_RMS_rise_frame': 8769285}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04924795598681255, 'sample_peak': 0.27868565917015076, 'strongest_50ms_RMS_rise_frame': 8760465}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.19581852294592686, 'sample_peak': 0.578725278377533, 'strongest_50ms_RMS_rise_frame': 8747235}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.07624724477617291, 'sample_peak': 0.3179754614830017, 'strongest_50ms_RMS_rise_frame': 8756055}}, 'source_rms': 0.19581852294592686, 'start_frame': 8727390}, {'end_frame': 8859690, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13852497034485484, 'sample_peak': 0.5376181602478027, 'strongest_50ms_RMS_rise_frame': 8857485}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.05157487681284148, 'sample_peak': 0.35615867376327515, 'strongest_50ms_RMS_rise_frame': 8848665}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1984076545002188, 'sample_peak': 0.5628674626350403, 'strongest_50ms_RMS_rise_frame': 8835435}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.057918752468660836, 'sample_peak': 0.3209746181964874, 'strongest_50ms_RMS_rise_frame': 8806770}}, 'source_rms': 0.1984076545002188, 'start_frame': 8771490}, {'end_frame': 8947890, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13642760769663753, 'sample_peak': 0.5318767428398132, 'strongest_50ms_RMS_rise_frame': 8945685}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04556756928706322, 'sample_peak': 0.3266061544418335, 'strongest_50ms_RMS_rise_frame': 8914815}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.19995989532178704, 'sample_peak': 0.5569031834602356, 'strongest_50ms_RMS_rise_frame': 8879535}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.08700030175156796, 'sample_peak': 0.41744154691696167, 'strongest_50ms_RMS_rise_frame': 8910405}}, 'source_rms': 0.19995989532178704, 'start_frame': 8859690}, {'end_frame': 9036090, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1375712162656028, 'sample_peak': 0.5100432634353638, 'strongest_50ms_RMS_rise_frame': 9033885}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.048319085370316366, 'sample_peak': 0.31038346886634827, 'strongest_50ms_RMS_rise_frame': 8958915}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1932068652057843, 'sample_peak': 0.5763213038444519, 'strongest_50ms_RMS_rise_frame': 9033885}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06431893798537752, 'sample_peak': 0.3456919193267822, 'strongest_50ms_RMS_rise_frame': 8967735}}, 'source_rms': 0.1932068652057843, 'start_frame': 8947890}, {'end_frame': 9124290, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13714934331238895, 'sample_peak': 0.5220751166343689, 'strongest_50ms_RMS_rise_frame': 9122085}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04451631094048726, 'sample_peak': 0.31913334131240845, 'strongest_50ms_RMS_rise_frame': 9069165}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1926755524948242, 'sample_peak': 0.5617102980613708, 'strongest_50ms_RMS_rise_frame': 9100035}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.08273736585985363, 'sample_peak': 0.3978561758995056, 'strongest_50ms_RMS_rise_frame': 9113265}}, 'source_rms': 0.1926755524948242, 'start_frame': 9036090}, {'end_frame': 9212490, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.14156535641276782, 'sample_peak': 0.5254502892494202, 'strongest_50ms_RMS_rise_frame': 9210285}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04669322559641558, 'sample_peak': 0.3108101189136505, 'strongest_50ms_RMS_rise_frame': 9179415}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.19589911135764396, 'sample_peak': 0.5420264005661011, 'strongest_50ms_RMS_rise_frame': 9199260}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.05754207912064101, 'sample_peak': 0.26945918798446655, 'strongest_50ms_RMS_rise_frame': 9139725}}, 'source_rms': 0.19589911135764396, 'start_frame': 9124290}, {'end_frame': 9300690, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13944053749877003, 'sample_peak': 0.525221049785614, 'strongest_50ms_RMS_rise_frame': 9254385}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0446113863272775, 'sample_peak': 0.3129377067089081, 'strongest_50ms_RMS_rise_frame': 9245565}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.19190228038729795, 'sample_peak': 0.5402295589447021, 'strongest_50ms_RMS_rise_frame': 9243360}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.07304706531304626, 'sample_peak': 0.33477064967155457, 'strongest_50ms_RMS_rise_frame': 9227925}}, 'source_rms': 0.19190228038729795, 'start_frame': 9212490}, {'end_frame': 9365958, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 3.0998578540952615e-06, 'sample_peak': 5.542409053305164e-05, 'strongest_50ms_RMS_rise_frame': 9309510}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.013620064231011015, 'sample_peak': 0.16455793380737305, 'strongest_50ms_RMS_rise_frame': 9305100}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.03812199689461343, 'sample_peak': 0.3207368552684784, 'strongest_50ms_RMS_rise_frame': 9305100}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.03507308526711115, 'sample_peak': 0.24044391512870789, 'strongest_50ms_RMS_rise_frame': 9320535}}, 'source_rms': 0.03812199689461343, 'start_frame': 9300690}], 'limitations': ['RMS changes and strongest energy rises do not identify lyrics or exact vocal activity.', 'Low vocal-stem energy does not establish voice absence; separated vocals can contain leakage.'], 'observed_downbeats_frames': [8418690, 8506890, 8595090, 8683290, 8727390, 8771490, 8859690, 8947890, 9036090, 9124290, 9212490, 9300690, 9365958], 'original_vocal_stem_PCM_sha256': '1edcd4b56aaf0a9cb3da92fb1d5b6a0f58ef72db80a5b040612a5e0def8b22be', 'rate': 44100, 'schema': 'observed-tail-bar-energy-v1', 'selection_is_not_phrase_classification': True, 'source_frames': 10092544, 'status': 'tail_analysis_complete', 'terminal_partial': {'duration_seconds': 16.475873015873017, 'end_frame': 10092544, 'frames': 726586, 'is_complete_observed_bar': False, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.00037661379818190407, 'sample_peak': 0.04128324240446091, 'strongest_50ms_RMS_rise_frame': 9815778}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.008696597286582997, 'sample_peak': 0.056030385196208954, 'strongest_50ms_RMS_rise_frame': 9840033}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.012859492030867194, 'sample_peak': 0.11643039435148239, 'strongest_50ms_RMS_rise_frame': 9588663}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0026317087659442455, 'sample_peak': 0.026783479377627373, 'strongest_50ms_RMS_rise_frame': 9588663}}, 'source_rms': 0.012859492030867194, 'start_frame': 9365958, 'status': 'measured'}}, 'offsets': [0, 88200, 176400, 264600, 352800, 441000, 529200, 617400, 705600]}, '6': {'tail': {'bars': [{'end_frame': 8782956, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.045787473200606096, 'sample_peak': 0.34157735109329224, 'strongest_50ms_RMS_rise_frame': 8730918}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 8.11151907390296e-06, 'sample_peak': 7.285457104444504e-05, 'strongest_50ms_RMS_rise_frame': 8706663}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.16805082806017396, 'sample_peak': 0.4745030403137207, 'strongest_50ms_RMS_rise_frame': 8781633}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.08685052578833152, 'sample_peak': 0.3592335283756256, 'strongest_50ms_RMS_rise_frame': 8770608}}, 'source_rms': 0.16805082806017396, 'start_frame': 8682408}, {'end_frame': 8883504, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.046208527661614866, 'sample_peak': 0.35185709595680237, 'strongest_50ms_RMS_rise_frame': 8831466}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 4.944161615547606e-06, 'sample_peak': 3.235757685615681e-05, 'strongest_50ms_RMS_rise_frame': 8807211}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.127832658350974, 'sample_peak': 0.4833106994628906, 'strongest_50ms_RMS_rise_frame': 8831466}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06852309942137609, 'sample_peak': 0.36774641275405884, 'strongest_50ms_RMS_rise_frame': 8844696}}, 'source_rms': 0.127832658350974, 'start_frame': 8782956}, {'end_frame': 8984052, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04846619621088584, 'sample_peak': 0.3707895278930664, 'strongest_50ms_RMS_rise_frame': 8907759}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 6.874189610253323e-06, 'sample_peak': 8.830501610646024e-05, 'strongest_50ms_RMS_rise_frame': 8905554}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1152007751386737, 'sample_peak': 0.4823964834213257, 'strongest_50ms_RMS_rise_frame': 8907759}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06409872970311734, 'sample_peak': 0.3141119182109833, 'strongest_50ms_RMS_rise_frame': 8969499}}, 'source_rms': 0.1152007751386737, 'start_frame': 8883504}, {'end_frame': 9084600, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.05625553161344208, 'sample_peak': 0.3384527564048767, 'strongest_50ms_RMS_rise_frame': 9052407}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 9.20563329914115e-06, 'sample_peak': 0.00012578367022797465, 'strongest_50ms_RMS_rise_frame': 9039177}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13652803630069446, 'sample_peak': 0.503883957862854, 'strongest_50ms_RMS_rise_frame': 9008307}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.08281168734334413, 'sample_peak': 0.33675506711006165, 'strongest_50ms_RMS_rise_frame': 9047997}}, 'source_rms': 0.13652803630069446, 'start_frame': 8984052}, {'end_frame': 9186030, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04855176242251763, 'sample_peak': 0.34081190824508667, 'strongest_50ms_RMS_rise_frame': 9108855}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 7.103347682663685e-06, 'sample_peak': 4.866638846579008e-05, 'strongest_50ms_RMS_rise_frame': 9108855}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.18399903896014622, 'sample_peak': 0.4942471385002136, 'strongest_50ms_RMS_rise_frame': 9089010}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.12405546198712603, 'sample_peak': 0.5547164082527161, 'strongest_50ms_RMS_rise_frame': 9135315}}, 'source_rms': 0.18399903896014622, 'start_frame': 9084600}, {'end_frame': 9286578, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04626865556187992, 'sample_peak': 0.33562561869621277, 'strongest_50ms_RMS_rise_frame': 9234540}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 5.988688394327923e-06, 'sample_peak': 6.327263690764084e-05, 'strongest_50ms_RMS_rise_frame': 9245565}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13500883131192246, 'sample_peak': 0.5049845576286316, 'strongest_50ms_RMS_rise_frame': 9285255}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06931264965402002, 'sample_peak': 0.38491368293762207, 'strongest_50ms_RMS_rise_frame': 9285255}}, 'source_rms': 0.13500883131192246, 'start_frame': 9186030}, {'end_frame': 9387126, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04720452067694299, 'sample_peak': 0.36155980825424194, 'strongest_50ms_RMS_rise_frame': 9361548}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 7.036480466558131e-06, 'sample_peak': 8.105286542559043e-05, 'strongest_50ms_RMS_rise_frame': 9365958}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.14755590179449804, 'sample_peak': 0.5080108642578125, 'strongest_50ms_RMS_rise_frame': 9361548}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.11155083018696203, 'sample_peak': 0.45573386549949646, 'strongest_50ms_RMS_rise_frame': 9374778}}, 'source_rms': 0.14755590179449804, 'start_frame': 9286578}, {'end_frame': 9487674, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.05205862111876438, 'sample_peak': 0.4268641173839569, 'strongest_50ms_RMS_rise_frame': 9462096}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 5.690083352822272e-06, 'sample_peak': 3.816291791736148e-05, 'strongest_50ms_RMS_rise_frame': 9462096}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13806807073801733, 'sample_peak': 0.4771403670310974, 'strongest_50ms_RMS_rise_frame': 9462096}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0822133054671053, 'sample_peak': 0.4494008421897888, 'strongest_50ms_RMS_rise_frame': 9424611}}, 'source_rms': 0.13806807073801733, 'start_frame': 9387126}, {'end_frame': 9589104, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04859148569089527, 'sample_peak': 0.3278127610683441, 'strongest_50ms_RMS_rise_frame': 9562644}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 6.433475583285125e-06, 'sample_peak': 5.391856757341884e-05, 'strongest_50ms_RMS_rise_frame': 9560439}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.18098284014587732, 'sample_peak': 0.4996688961982727, 'strongest_50ms_RMS_rise_frame': 9586899}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.11691204864255582, 'sample_peak': 0.5486652255058289, 'strongest_50ms_RMS_rise_frame': 9489879}}, 'source_rms': 0.18098284014587732, 'start_frame': 9487674}, {'end_frame': 9689652, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04787512491118075, 'sample_peak': 0.34250229597091675, 'strongest_50ms_RMS_rise_frame': 9613359}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 9.122665835738868e-06, 'sample_peak': 0.00014848593855276704, 'strongest_50ms_RMS_rise_frame': 9661869}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13476770472497504, 'sample_peak': 0.4759453535079956, 'strongest_50ms_RMS_rise_frame': 9664074}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06831380055846648, 'sample_peak': 0.4448132812976837, 'strongest_50ms_RMS_rise_frame': 9672894}}, 'source_rms': 0.13476770472497504, 'start_frame': 9589104}, {'end_frame': 9790200, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04618693668121701, 'sample_peak': 0.3657725751399994, 'strongest_50ms_RMS_rise_frame': 9764622}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 5.7875143626333395e-06, 'sample_peak': 4.0410523070022464e-05, 'strongest_50ms_RMS_rise_frame': 9713907}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.11405469432964156, 'sample_peak': 0.47051703929901123, 'strongest_50ms_RMS_rise_frame': 9713907}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06407040267056742, 'sample_peak': 0.26543018221855164, 'strongest_50ms_RMS_rise_frame': 9722727}}, 'source_rms': 0.11405469432964156, 'start_frame': 9689652}, {'end_frame': 9890748, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06412188045308018, 'sample_peak': 0.35625964403152466, 'strongest_50ms_RMS_rise_frame': 9865170}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 6.807762083837419e-06, 'sample_peak': 4.4041524233762175e-05, 'strongest_50ms_RMS_rise_frame': 9814455}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13045462522562587, 'sample_peak': 0.46855250000953674, 'strongest_50ms_RMS_rise_frame': 9827685}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06433835344481045, 'sample_peak': 0.2402082085609436, 'strongest_50ms_RMS_rise_frame': 9825480}}, 'source_rms': 0.13045462522562587, 'start_frame': 9790200}], 'limitations': ['RMS changes and strongest energy rises do not identify lyrics or exact vocal activity.', 'Low vocal-stem energy does not establish voice absence; separated vocals can contain leakage.'], 'observed_downbeats_frames': [8682408, 8782956, 8883504, 8984052, 9084600, 9186030, 9286578, 9387126, 9487674, 9589104, 9689652, 9790200, 9890748], 'original_vocal_stem_PCM_sha256': '00644b2f10d724cc33b15fa10d7e24e2b445a28043186e1b01eac3cbbb423b6e', 'rate': 44100, 'schema': 'observed-tail-bar-energy-v1', 'selection_is_not_phrase_classification': True, 'source_frames': 10316800, 'status': 'tail_analysis_complete', 'terminal_partial': {'duration_seconds': 9.661043083900227, 'end_frame': 10316800, 'frames': 426052, 'is_complete_observed_bar': False, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.010692747320060704, 'sample_peak': 0.27599844336509705, 'strongest_50ms_RMS_rise_frame': 9901773}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 1.0648452417231798e-06, 'sample_peak': 1.796329888748005e-05, 'strongest_50ms_RMS_rise_frame': 9901773}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.042555687145382534, 'sample_peak': 0.45268237590789795, 'strongest_50ms_RMS_rise_frame': 9897363}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.028825987610388713, 'sample_peak': 0.21467004716396332, 'strongest_50ms_RMS_rise_frame': 9895158}}, 'source_rms': 0.042555687145382534, 'start_frame': 9890748, 'status': 'measured'}}, 'offsets': [0, 100548, 201978, 302526, 403074, 504504, 605052, 705600, 807030]}, '10': {'tail': {'bars': [{'end_frame': 9128700, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.07911168312872892, 'sample_peak': 0.6975557208061218, 'strongest_50ms_RMS_rise_frame': 9100917}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.003799239675853111, 'sample_peak': 0.06757718324661255, 'strongest_50ms_RMS_rise_frame': 9083277}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1693779570018368, 'sample_peak': 0.9308328032493591, 'strongest_50ms_RMS_rise_frame': 9074457}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.11814054159034319, 'sample_peak': 0.7131206393241882, 'strongest_50ms_RMS_rise_frame': 9111942}}, 'source_rms': 0.1693779570018368, 'start_frame': 9023742}, {'end_frame': 9233658, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.07346694714210429, 'sample_peak': 0.7143065333366394, 'strongest_50ms_RMS_rise_frame': 9179415}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.006140520655324242, 'sample_peak': 0.08805470168590546, 'strongest_50ms_RMS_rise_frame': 9181620}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.15698147788476569, 'sample_peak': 0.9871383905410767, 'strongest_50ms_RMS_rise_frame': 9179415}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.10881643630578933, 'sample_peak': 0.7367051839828491, 'strongest_50ms_RMS_rise_frame': 9188235}}, 'source_rms': 0.15698147788476569, 'start_frame': 9128700}, {'end_frame': 9337734, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06099897393459081, 'sample_peak': 0.6095448732376099, 'strongest_50ms_RMS_rise_frame': 9257913}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.006401688577645064, 'sample_peak': 0.08101949095726013, 'strongest_50ms_RMS_rise_frame': 9286578}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.13600251899783014, 'sample_peak': 0.8281915783882141, 'strongest_50ms_RMS_rise_frame': 9284373}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.09617132676961139, 'sample_peak': 0.5348156094551086, 'strongest_50ms_RMS_rise_frame': 9330678}}, 'source_rms': 0.13600251899783014, 'start_frame': 9233658}, {'end_frame': 9442692, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.05650249529261404, 'sample_peak': 0.47527390718460083, 'strongest_50ms_RMS_rise_frame': 9414909}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0036192697484707065, 'sample_peak': 0.09240445494651794, 'strongest_50ms_RMS_rise_frame': 9430344}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.1162525238350551, 'sample_peak': 0.8019710779190063, 'strongest_50ms_RMS_rise_frame': 9395064}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.07573495959257726, 'sample_peak': 0.5068793892860413, 'strongest_50ms_RMS_rise_frame': 9395064}}, 'source_rms': 0.1162525238350551, 'start_frame': 9337734}, {'end_frame': 9546768, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.04682538298075055, 'sample_peak': 0.4352112412452698, 'strongest_50ms_RMS_rise_frame': 9493407}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0017789580877392195, 'sample_peak': 0.03460872173309326, 'strongest_50ms_RMS_rise_frame': 9482382}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.09723887972529026, 'sample_peak': 0.6197181940078735, 'strongest_50ms_RMS_rise_frame': 9500022}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.06461131291017845, 'sample_peak': 0.31470775604248047, 'strongest_50ms_RMS_rise_frame': 9500022}}, 'source_rms': 0.09723887972529026, 'start_frame': 9442692}, {'end_frame': 9651726, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.03447979707799061, 'sample_peak': 0.30673640966415405, 'strongest_50ms_RMS_rise_frame': 9623943}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0031810114958887737, 'sample_peak': 0.046395428478717804, 'strongest_50ms_RMS_rise_frame': 9599688}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.07225359481119804, 'sample_peak': 0.415892094373703, 'strongest_50ms_RMS_rise_frame': 9573228}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.048294444205816876, 'sample_peak': 0.2883530259132385, 'strongest_50ms_RMS_rise_frame': 9632763}}, 'source_rms': 0.07225359481119804, 'start_frame': 9546768}, {'end_frame': 9756684, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.025034536949304322, 'sample_peak': 0.25915881991386414, 'strongest_50ms_RMS_rise_frame': 9728901}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0021404399553853347, 'sample_peak': 0.03576513007283211, 'strongest_50ms_RMS_rise_frame': 9704646}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.05271510178038475, 'sample_peak': 0.3159072697162628, 'strongest_50ms_RMS_rise_frame': 9748746}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.034479620301122234, 'sample_peak': 0.17028197646141052, 'strongest_50ms_RMS_rise_frame': 9748746}}, 'source_rms': 0.05271510178038475, 'start_frame': 9651726}, {'end_frame': 9861642, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.015730409982584823, 'sample_peak': 0.15725310146808624, 'strongest_50ms_RMS_rise_frame': 9833859}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.00011787516876290283, 'sample_peak': 0.0020029698498547077, 'strongest_50ms_RMS_rise_frame': 9763299}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.031777763378783304, 'sample_peak': 0.24587701261043549, 'strongest_50ms_RMS_rise_frame': 9774324}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.020565886939854283, 'sample_peak': 0.12736183404922485, 'strongest_50ms_RMS_rise_frame': 9787554}}, 'source_rms': 0.031777763378783304, 'start_frame': 9756684}, {'end_frame': 9965718, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.009001180205886852, 'sample_peak': 0.10415326803922653, 'strongest_50ms_RMS_rise_frame': 9912357}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.00010899640985309077, 'sample_peak': 0.002391545567661524, 'strongest_50ms_RMS_rise_frame': 9901332}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.021275678301886584, 'sample_peak': 0.1499796211719513, 'strongest_50ms_RMS_rise_frame': 9938817}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.01585052174190777, 'sample_peak': 0.07140291482210159, 'strongest_50ms_RMS_rise_frame': 9938817}}, 'source_rms': 0.021275678301886584, 'start_frame': 9861642}, {'end_frame': 10070676, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.005612282973449055, 'sample_peak': 0.05323110520839691, 'strongest_50ms_RMS_rise_frame': 9992178}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0002674771519196139, 'sample_peak': 0.003310325089842081, 'strongest_50ms_RMS_rise_frame': 10018638}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.013676507826400166, 'sample_peak': 0.09410914033651352, 'strongest_50ms_RMS_rise_frame': 10042893}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.010618611487967073, 'sample_peak': 0.07270754873752594, 'strongest_50ms_RMS_rise_frame': 10042893}}, 'source_rms': 0.013676507826400166, 'start_frame': 9965718}, {'end_frame': 10174752, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.003228078265255454, 'sample_peak': 0.03637231886386871, 'strongest_50ms_RMS_rise_frame': 10147851}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.00015327604427949553, 'sample_peak': 0.0013898678589612246, 'strongest_50ms_RMS_rise_frame': 10110366}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0074350160050560615, 'sample_peak': 0.05163939297199249, 'strongest_50ms_RMS_rise_frame': 10108161}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.005332124595894329, 'sample_peak': 0.03359737992286682, 'strongest_50ms_RMS_rise_frame': 10132416}}, 'source_rms': 0.0074350160050560615, 'start_frame': 10070676}, {'end_frame': 10279710, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0012897080573678536, 'sample_peak': 0.01518772542476654, 'strongest_50ms_RMS_rise_frame': 10201212}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0001810263977299235, 'sample_peak': 0.0015547266229987144, 'strongest_50ms_RMS_rise_frame': 10183572}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0025291377703989116, 'sample_peak': 0.020217301324009895, 'strongest_50ms_RMS_rise_frame': 10201212}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.0016363267786749657, 'sample_peak': 0.00960858166217804, 'strongest_50ms_RMS_rise_frame': 10243107}}, 'source_rms': 0.0025291377703989116, 'start_frame': 10174752}], 'limitations': ['RMS changes and strongest energy rises do not identify lyrics or exact vocal activity.', 'Low vocal-stem energy does not establish voice absence; separated vocals can contain leakage.'], 'observed_downbeats_frames': [9023742, 9128700, 9233658, 9337734, 9442692, 9546768, 9651726, 9756684, 9861642, 9965718, 10070676, 10174752, 10279710], 'original_vocal_stem_PCM_sha256': '2de0188c53d97904045c2d9d4a9f0f615584743eb131906203ce15e290905437', 'rate': 44100, 'schema': 'observed-tail-bar-energy-v1', 'selection_is_not_phrase_classification': True, 'source_frames': 10469340, 'status': 'tail_analysis_complete', 'terminal_partial': {'duration_seconds': 4.3, 'end_frame': 10469340, 'frames': 189630, 'is_complete_observed_bar': False, 'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.00015394324668439765, 'sample_peak': 0.00383405270986259, 'strongest_50ms_RMS_rise_frame': 10286325}, 'other': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 1.5144927541717843e-05, 'sample_peak': 0.0002904883003793657, 'strongest_50ms_RMS_rise_frame': 10299555}, 'source': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.000252511983557874, 'sample_peak': 0.006319110281765461, 'strongest_50ms_RMS_rise_frame': 10306170}, 'vocals': {'rise_is_not_phonation_or_phrase_truth': True, 'rms': 0.00016428189638870004, 'sample_peak': 0.0026694186963140965, 'strongest_50ms_RMS_rise_frame': 10436265}}, 'source_rms': 0.000252511983557874, 'start_frame': 10279710, 'status': 'measured'}}, 'offsets': [0, 104076, 209916, 313992, 418950, 523026, 627984, 732942, 837900]}}


def actual(order):
    data=copy.deepcopy(ACTUAL[str(order)])
    return data['tail'],data['offsets']


def arguments(report,offsets,**changes):
    return dict(bed_bar_offsets_frames=offsets,
        expected_source_frames=report['source_frames'],expected_rate=report['rate'],
        expected_vocal_pcm_sha256=report['original_vocal_stem_PCM_sha256'],
        expected_observed_downbeats_frames=list(report['observed_downbeats_frames']),
        maximum_end_fade_frames=4410,**changes)


def select(report,offsets,**changes):
    kwargs=arguments(report,offsets);kwargs.update(changes)
    return T.select_tail_transition(report,offsets[-1],**kwargs)


def synthetic(levels=(1.,1.,1.,1.,.5,.5,.5),*,partial_level=.5,partial_frames=2000):
    rate,width=8000,4000
    anchors=list(range(0,(len(levels)+1)*width,width))
    def roles(value):
        return {role:{'rms':value,'sample_peak':2*value if value is not None else None,
            'strongest_50ms_RMS_rise_frame':None,'rise_is_not_phonation_or_phrase_truth':True}
            for role in ('source','drums','other','vocals')}
    bars=[dict(start_frame=a,end_frame=b,source_rms=level,roles=roles(level))
        for a,b,level in zip(anchors,anchors[1:],levels)]
    frames=anchors[-1]+partial_frames
    part_value=partial_level if partial_frames else None
    partial=dict(start_frame=anchors[-1],end_frame=frames,frames=partial_frames,
        duration_seconds=partial_frames/rate,is_complete_observed_bar=False,
        status='measured' if partial_frames else 'empty_at_observed_EOF',
        source_rms=part_value,roles=roles(part_value))
    report=dict(schema='observed-tail-bar-energy-v1',status='tail_analysis_complete',
        source_frames=frames,rate=rate,observed_downbeats_frames=anchors,bars=bars,
        terminal_partial=partial,original_vocal_stem_PCM_sha256='a'*64,
        selection_is_not_phrase_classification=True)
    return report,list(range(0,32001,4000))


def test_original_case10_event_is_transition_then_immediate_next_entry_without_metadata_mutation():
    report,offsets=actual(10);before=copy.deepcopy(report)
    result=select(report,offsets)
    assert result['previous_bar_frame']==9546768
    assert result['entry_frame']==9651726
    assert result['terminal_decline_event_frame']==9546768
    assert result['fade_confirmation']=='two_complete_intervals'
    assert result['entry_frame']+offsets[-1]==10489626
    assert result['end_fade_frames']==4410
    assert result['entry_frame']+offsets[-1]-result['end_fade_frames']==10485216
    assert 10485216>report['source_frames']==10469340
    assert result['explicit_diagnostic_override'] is False
    assert result['physical_fade_onset_established'] is False
    assert result['global_constant_BPM_used'] is False
    assert result['complete_original_tail_fits_bed'] is True
    assert report==before


def test_original_case04_stays_refused_for_actual_tail_and_irregular_transition_geometry():
    report,offsets=actual(4)
    assert report['source_frames']-9365958==726586>offsets[-1]==705600
    assert 9365958-9300690==65268
    with pytest.raises(ValueError):select(report,offsets)


def test_original_case06_stays_refused_without_complete_terminal_decline_or_next_event():
    report,offsets=actual(6)
    assert report['terminal_partial']['frames']==426052
    assert report['terminal_partial']['duration_seconds']>9.6
    with pytest.raises(ValueError,match='no_supported_terminal_decline_or_energetic_tail'):
        select(report,offsets)


def test_synthetic_first_qualified_decline_maps_to_start_and_only_immediate_next_observed_entry():
    report,offsets=synthetic();result=select(report,offsets)
    assert result['previous_bar_frame']==16000 and result['entry_frame']==20000
    assert result['terminal_decline_event_frame']==16000
    assert result['entry_frame']==report['observed_downbeats_frames'][5]
    assert result['selection_is_not_phrase_classification'] is True
    assert result['physical_fade_onset_established'] is False


def test_earliest_pair_fit_failure_cannot_search_a_later_fitting_decline():
    report,offsets=synthetic([1.,1.]+[.5**i for i in range(1,11)],partial_level=.5**11)
    assert 12000+offsets[-1]<report['source_frames']
    assert 20000+offsets[-1]>report['source_frames']
    with pytest.raises(ValueError,match='earliest_pair_does_not_fit_complete_original_tail'):
        select(report,offsets)


def test_low_EOF_partial_is_not_a_complete_forward_bar_or_a_fabricated_next_downbeat():
    report,offsets=synthetic([1.,1.,1.],partial_level=.1,partial_frames=4000)
    before=list(report['observed_downbeats_frames'])
    assert report['source_frames'] not in before
    with pytest.raises(ValueError,match='no_supported_terminal_decline_or_energetic_tail'):
        select(report,offsets)
    assert report['observed_downbeats_frames']==before


def test_temporary_break_rebound_and_hot_EOF_keep_persistence_required():
    report,offsets=synthetic([1.,1.,.5,.5,1.,.5,.5],partial_level=.5)
    result=select(report,offsets)
    assert result['previous_bar_frame']==20000 and result['entry_frame']==24000
    for levels in ([1.,1.,.5,.5,1.,1.,1.],[1.,1.,1.,1.,.5,.5,.5]):
        bad,off=synthetic(levels,partial_level=1.)
        with pytest.raises(ValueError,match='no_supported_terminal_decline_or_energetic_tail'):
            select(bad,off)


def test_one_complete_forward_interval_requires_at_least400ms_measured_EOF_evidence():
    good,offsets=synthetic([1.,1.,.5],partial_frames=3200)
    result=select(good,offsets)
    assert result['previous_bar_frame']==8000 and result['entry_frame']==12000
    assert result['fade_confirmation']=='one_complete_interval_plus_EOF_partial_at_least_400ms'
    for count in (3199,0):
        bad,off=synthetic([1.,1.,.5],partial_frames=count)
        with pytest.raises(ValueError):select(bad,off)


def test_energetic_fallback_uses_latest_real_anchor_without_inventing_terminal_event():
    report,offsets=synthetic([1.]*7,partial_level=1.)
    result=select(report,offsets)
    assert result['entry_frame']==28000 and result['previous_bar_frame']==24000
    assert result['terminal_decline_event_frame'] is None
    assert result['entry_frame'] in report['observed_downbeats_frames']
    assert result['entry_frame']<report['source_frames']


def test_independent_source_rate_vocal_digest_and_observed_grid_binding_cannot_be_rewritten():
    report,offsets=synthetic();proof=arguments(report,offsets)
    for key,value in [('expected_source_frames',report['source_frames']+1),('expected_rate',44100),
            ('expected_vocal_pcm_sha256','b'*64),
            ('expected_observed_downbeats_frames',report['observed_downbeats_frames'][:-1])]:
        changed=dict(proof);changed[key]=value
        with pytest.raises(ValueError):T.select_tail_transition(report,offsets[-1],**changed)
    for key,value in [('source_frames',True),('rate','8000'),('original_vocal_stem_PCM_sha256','b'*64),
            ('status','unowned_complete'),('schema','unowned_schema')]:
        changed=copy.deepcopy(report);changed[key]=value
        with pytest.raises(ValueError):T.select_tail_transition(changed,offsets[-1],**proof)


def test_full_bar_span_and_all_four_role_observations_require_finite_consistent_values():
    report,offsets=synthetic()
    changes=[lambda x:x['bars'][0].update(start_frame=1),
        lambda x:x['bars'][0].update(end_frame=3999),
        lambda x:x['bars'][0].update(source_rms=.5),
        lambda x:x['bars'][0]['roles'].pop('vocals'),
        lambda x:x['bars'][0]['roles']['other'].update(rms=float('nan')),
        lambda x:x['bars'][0]['roles']['drums'].update(sample_peak=-1),
        lambda x:x['bars'][0]['roles']['vocals'].update(strongest_50ms_RMS_rise_frame=5000),
        lambda x:x['bars'][0]['roles']['source'].update(rise_is_not_phonation_or_phrase_truth=False)]
    for mutate in changes:
        bad=copy.deepcopy(report);mutate(bad)
        with pytest.raises(ValueError):select(bad,offsets)


def test_EOF_partial_is_explicit_and_cannot_change_its_duration_span_or_source_energy():
    report,offsets=synthetic()
    for key,value in [('start_frame',28001),('end_frame',30001),('frames',2001),
            ('duration_seconds',.5),('is_complete_observed_bar',True),('status','full_bar'),
            ('source_rms',float('inf'))]:
        bad=copy.deepcopy(report);bad['terminal_partial'][key]=value
        with pytest.raises(ValueError):select(bad,offsets)
    bad=copy.deepcopy(report);bad.pop('terminal_partial')
    with pytest.raises(ValueError):select(bad,offsets)


def test_eight_bar_clock_width_and_ending_fade_cap_refuse_invalid_geometry_without_resizing():
    report,offsets=synthetic()
    for bad in (offsets[:5],offsets[:-1]+[31999],offsets[:3]+[True]+offsets[4:],
            [0,1000,8000,12000,16000,20000,24000,28000,32000]):
        with pytest.raises(ValueError):T.select_tail_transition(report,32000,
            **dict(arguments(report,offsets),bed_bar_offsets_frames=bad))
    for value in (True,-1,1.5):
        with pytest.raises(ValueError):select(report,offsets,maximum_end_fade_frames=value)
    before=copy.deepcopy(report);result=select(report,offsets,maximum_end_fade_frames=100000)
    assert result['end_fade_frames']==result['entry_frame']+offsets[-1]-report['source_frames']
    assert report==before


def test_selected_pair_uses_actual_existing_assembler_and_reference_preserving_unity_vocal_to_EOF():
    D=load('tail_transition_actual_outro',HERE.parent/'mvsep-outro-loop/runner.py')
    R=load('tail_transition_actual_reference',HERE/'reference_handoff.py')
    rate,width,frames=8000,4000,30000
    instrumental=np.full((frames,2),.25,np.float32);instrumental[16000:]=.125
    vocal=np.full((frames,2),.03125,np.float32)
    source=(instrumental+vocal).astype(np.float32)
    bed=np.full((32000,2),.125,np.float32);effect=np.zeros((width,2),np.float32)
    anchors=list(range(0,28001,width));offsets=list(range(0,32001,width))
    report=D.analyze_tail(source,instrumental,instrumental,vocal,rate,
        observed_downbeats_frames=anchors)
    decision=select(report,offsets)
    assert decision['previous_bar_frame']==16000 and decision['entry_frame']==20000
    kwargs=dict(entry_frame=decision['entry_frame'],previous_bar_frame=decision['previous_bar_frame'],
        observed_downbeats_frames=anchors,bed_bar_offsets_frames=offsets,
        end_fade_frames=decision['end_fade_frames'])
    actual,joined=D.assemble_outro(source,vocal,bed,effect,rate,**kwargs)
    assert np.array_equal(actual[:16000],source[:16000])
    assert len(actual)==52000 and len(actual)-kwargs['end_fade_frames']>=frames
    assert np.array_equal(actual[20000:frames],bed[:frames-20000]+vocal[20000:])
    reviewed=R.review_outro(source,vocal,bed,actual,effect,rate,**kwargs)
    assert reviewed['accepted'] is True and reviewed['musical_acceptance'] is False
    pulse=np.zeros_like(source);pulse[18000:18100]=np.float32(1/64)
    changed,_=D.assemble_outro(source+pulse,vocal+pulse,bed,effect,rate,**kwargs)
    # The source-minus-vocal music is unchanged; original vocal pulse survives
    # coefficient1 even inside the transition, rather than being crossfaded away.
    assert np.array_equal(changed[18000:18100]-actual[18000:18100],pulse[18000:18100])


def test_renderer_default_remains_legacy_and_explicit_helper_is_source_bound_once_before_master(tmp_path,monkeypatch):
    from types import SimpleNamespace
    import djai.quality as Q
    B=load('tail_wiring_existing_generic_controls',HERE/'test_runner.py')
    D=B.D
    actual_outro=load('tail_wiring_existing_outro',HERE.parent/'mvsep-outro-loop/runner.py')
    for mode in ('legacy','terminal_transition'):
        with monkeypatch.context() as patch:
            scenario=tmp_path/mode;scenario.mkdir()
            job,arrays,state=B.render_seam(scenario,patch)
            events=[];captured=[];legacy_calls=[]
            original_load=D.load_adapter
            def adapter(repo,name):
                module=original_load(repo,name)
                if name!='mvsep-outro-loop':return module
                choose=module.select_tail_entry
                def legacy(*args):
                    legacy_calls.append(True);return choose(*args)
                return SimpleNamespace(analyze_tail=module.analyze_tail,
                    select_tail_entry=legacy,assemble_outro=module.assemble_outro,
                    pcm_hash=actual_outro.pcm_hash)
            patch.setattr(D,'load_adapter',adapter)
            def helper(report,bed_frames,**kwargs):
                assert mode=='terminal_transition' and state['masters']==[]
                assert report=={'software_seam':True}
                assert bed_frames==705600
                assert kwargs==dict(bed_bar_offsets_frames=list(range(0,705601,88200)),
                    maximum_end_fade_frames=4410,expected_source_frames=len(arrays['source']),
                    expected_rate=44100,expected_vocal_pcm_sha256=actual_outro.pcm_hash(arrays['vocals']),
                    expected_observed_downbeats_frames=list(range(0,1058401,88200)))
                captured.append(kwargs);events.append('helper')
                return dict(state['selection'],policy='terminal_transition_event_roles_v1',policy_version=1)
            patch.setattr(D,'load_tail_transition',lambda repo:SimpleNamespace(select_tail_transition=helper))
            master=Q.master_peak_copy
            def once(*args,**kwargs):
                if mode=='terminal_transition':assert len(captured)==1
                events.append('master');return master(*args,**kwargs)
            patch.setattr(Q,'master_peak_copy',once)
            output=scenario/'render'
            result=(D.render_saved(job,output) if mode=='legacy' else
                D.render_saved(job,output,tail_policy=mode))
            assert result['tail_policy']==mode and len(state['masters'])==1
            assert events==(['master'] if mode=='legacy' else ['helper','master'])
            assert len(legacy_calls)==(1 if mode=='legacy' else 0)
            assert result['musical_acceptance'] is result['professional_audio_review_passed'] is False


def test_batch_default_preserves_legacy_but_requested_transition_requires_exact_result_policy(tmp_path,monkeypatch):
    B=load('tail_wiring_existing_batch_controls',HERE/'test_batch_render.py')
    M=B.B
    for mode in ('legacy','missing_policy','wrong_selection_tag','valid_explicit'):
        with monkeypatch.context() as patch:
            scenario=tmp_path/mode;scenario.mkdir()
            artifact,original,pins,rows=B.prepare(scenario,patch)
            calls=[]
            def guard(arguments):
                calls.append(arguments)
                if arguments[0].endswith('/launch.py'):
                    analysis=Path(B.argument(arguments,'--work-root'));analysis.mkdir()
                    (analysis/'PRIVATE-ANALYZED-RENDER-JOB.json').write_text('{}',encoding='utf-8')
                    return 0
                if mode=='legacy':assert '--tail-policy' not in arguments
                else:assert B.argument(arguments,'--tail-policy')=='terminal_transition'
                export=B.write_synthetic_render(arguments)
                report=json.loads((export/'RESULT.json').read_bytes())
                if mode!='missing_policy':
                    report['tail_policy']='legacy' if mode=='legacy' else 'terminal_transition'
                    report['outro_selection']={'policy':('wrong_unowned_policy'
                        if mode=='wrong_selection_tag' else 'terminal_transition_event_roles_v1')}
                    (export/'RESULT.json').write_text(json.dumps(report),encoding='utf-8')
                return 0
            patch.setattr(M,'guarded',guard)
            root=scenario/'output'
            result=(M.run(artifact,pins,root,1) if mode=='legacy' else
                M.run(artifact,pins,root,1,tail_policy='terminal_transition'))
            admitted=mode in ('legacy','valid_explicit')
            assert len(calls)==2
            assert result['engineering_candidates']==int(admitted)
            assert result['refused_tracks']==int(not admitted)
            assert (root/'verified-candidates/01/RESULT.json').exists()==admitted
            assert result['tail_policy']==('legacy' if mode=='legacy' else 'terminal_transition')
            assert result['musical_acceptance'] is result['professional_qualified'] is False
