from pathlib import Path
p=Path('.runtime/el-haraka-correction-20261014/stage_final.py');s=p.read_text();s=s.replace("'src/djai/intro_preparation.py','tests/test_intro_preparation.py'","'src/djai/intro_preparation.py','src/djai/intro_selection.py','tests/test_intro_preparation.py'");p.write_text(s)
