from pathlib import Path
p=Path('tests/test_intro_selection.py')
s=p.read_text(encoding='utf-8').replace("'end_frame': onset + 1000", "'end_frame': onset + 1600")
p.write_text(s,encoding='utf-8')
