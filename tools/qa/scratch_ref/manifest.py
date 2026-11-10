import json, csv, hashlib, os
D = "/home/user/research/scratching/sounds/citizen-dj"
ZIP_URL = "https://s3.amazonaws.com/citizen-dj-assets.labs.loc.gov/samplepacks/loc.gov_tony-schwartz_wav.zip"
zsha = hashlib.sha256(open(f"{D}/raw/loc.gov_tony-schwartz_wav.zip", "rb").read()).hexdigest()
scan = {r['file']: r for r in json.load(open("cdj_scan.json")) if "error" not in r}
asr = {**json.load(open("asr_all.json")), **json.load(open("asr_out3.json"))}
form = {o['file']: o for o in json.load(open("formants.json"))}
meta = {r['clipFilename']: r for r in csv.DictReader(open(f"{D}/pack/one_shots.csv"))}
GRANT = ("This sound recording is free to use and reuse. You can copy, modify, distribute and perform the work, even for "
         "commercial purposes, all without asking permission. Attribution is recommended but not required.")
clips = []
for line in open(f"{D}/picks.txt"):
    h, f = line.strip().split("\t")
    m, s = meta[f], scan[f]
    att = open(f"{D}/pack/attributions/{m['itemFilename'].split('.')[0] and f.rsplit('_', 2)[0]}.txt").read()
    assert GRANT in att, f
    credit = [l for l in att.splitlines() if l.startswith("Contains samples")][0]
    clips.append(dict(name=h, file=f, zip_member=f"one_shots/{f}", sha256=hashlib.sha256(open(f"{D}/clips/{f}", "rb").read()).hexdigest(),
                      bytes=os.path.getsize(f"{D}/clips/{f}"), item_title=m['itemTitle'], item_id=m['itemId'], item_url=m['itemUrl'],
                      start_ms_in_item=int(m['start']), dur_ms=int(m['dur']), sr=s['sr'], channels=s['ch'],
                      transcript_machine=asr.get(f, ""), licence="loc-free-reuse", rights=GRANT, credit=credit,
                      measured=dict(peak_dbfs=s['peak_dbfs'], voiced_share=s['voiced'], f0_median_hz=s['f0_med'],
                                    longest_steady_voiced_s=form.get(f, {}).get('run_s', s['stable_run_s']),
                                    f1_hz=form.get(f, {}).get('f1'), f2_hz=form.get(f, {}).get('f2'),
                                    quiet_frames_db_under_loud=s['floor_db'], hiss_5_8k_db=s['hiss_db'],
                                    attack_ms=s['attack_ms'], decay_30db_ms=s['decay_ms'])))
out = dict(collection="Citizen DJ, Tony Schwartz Collection at the Library of Congress", pack_url=ZIP_URL, pack_sha256=zsha,
           pack_page="https://citizen-dj.labs.loc.gov/loc-tony-schwartz/use/", fetched="2026-11-10", licence_key="loc-free-reuse",
           rights=GRANT, clips=clips)
json.dump(out, open(f"{D}/MANIFEST-citizen-dj.json", "w"), indent=1)
print(zsha, len(clips))
