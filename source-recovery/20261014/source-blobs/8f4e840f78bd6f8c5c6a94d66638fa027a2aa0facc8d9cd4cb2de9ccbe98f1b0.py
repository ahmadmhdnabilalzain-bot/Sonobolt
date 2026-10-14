from pathlib import Path
p=Path('src/djai/intro_selection.py')
s=p.read_text(encoding='utf-8').replace("pickup_bound = round(rate * .07)  # 50 ms activity window + 20 ms grid frame.", "pickup_bound = round(rate * .07)  # Arrangement tolerance; not certified ASR/grid error.")
s=s.replace("supported source bar containing earliest estimated vocal activity; word timing remains unchanged", "supported source bar containing earliest corroborated word timestamp; source timing remains unchanged")
s=s.replace("'Activity thresholds do not establish absence of quieter vocals or residual voice.'", "'Agreement of voice and word estimates does not establish absence of quieter or earlier unrecognized singing.'")
p.write_text(s,encoding='utf-8')
