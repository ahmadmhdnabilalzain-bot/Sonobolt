from pathlib import Path
exec(compile(Path('/tmp/djai-el-haraka-diagnose-candidates-20261014.py').read_text().split('rows = []')[0], '<diagnosis setup>', 'exec'))
rows = []
beat = round(width/selection['beats_per_bar'])
with tempfile.TemporaryDirectory() as folder:
    for db in (1.5,3.):
        shaped = base.copy()
        gain = np.full(beat,10**(db/20))
        rise = max(1,beat//2)
        gain[:rise] = 1+(10**(db/20)-1)*(.5-.5*np.cos(np.linspace(0,np.pi,rise)))
        shaped[-beat:] = (shaped[-beat:].astype(np.float64)*gain[:,None]).astype(np.float32)
        for fade in [width,round(width/4),round(width/8)]:
            prefix,_ = assemble_prefix(shaped,effect,preroll,construction['final_bar_start_frame'],base_fade_frames=fade)
            path = Path(folder)/(str(db)+'-'+str(fade)+'.wav')
            sf.write(path,np.concatenate((prefix,reference)),header.samplerate,subtype='FLOAT')
            review = audit_intro_handoff(path,len(prefix))
            rows.append({'gain_db':db,'fade_frames':fade,'M':review['momentary_delta_lu'],
                         'S':review['short_term_delta_lu'],'true_peak':review['meter']['summary']['true_peak_dbfs'],
                         'status':review['status']})
print(json.dumps(rows,indent=2))
