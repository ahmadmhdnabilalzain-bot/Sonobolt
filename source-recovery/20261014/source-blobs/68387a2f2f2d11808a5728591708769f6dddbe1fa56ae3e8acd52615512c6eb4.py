from pathlib import Path
p=Path('tests/test_intro_selection.py')
s=p.read_text(encoding='utf-8')+'''

def test_equally_restrained_donors_prefer_less_source_vocal_workload(tmp_path):
    stems, grid, arrays = fixture(tmp_path)
    arrays['drums'][80:6480] = [.1, -.1]
    arrays['other'][80:6480] = .001
    arrays['vocals'][80:3280] = .2
    save(stems, arrays)
    result = select(stems, grid)
    assert result['status'] == 'selected'
    assert result['source_start_frame'] == 3280
    assert result['metrics']['source_vocal_to_rhythm_ratio'] == 0
    assert result['voice_absence_established'] is False
'''
p.write_text(s,encoding='utf-8')
p=Path('src/djai/intro_selection.py')
s=p.read_text(encoding='utf-8').replace("'method': 'low other-stem RMS relative to rhythmic stems among supported source four-bar windows',", "'method': 'low other-stem RMS relative to rhythmic stems; tied donors prefer lower measured source-vocal workload',")
p.write_text(s,encoding='utf-8')
