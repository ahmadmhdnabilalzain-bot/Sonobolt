from pathlib import Path
p=Path('src/djai/intro_selection.py')
s=p.read_text(encoding='utf-8').replace("if unicodedata.category(character) not in ('Mn', 'Cf'))", "if unicodedata.category(character) != 'Cf')")
s=s.replace("NFKC casefold, combining-mark removal, boundary punctuation stripping", "NFKC casefold, format-mark removal, boundary punctuation stripping")
p.write_text(s,encoding='utf-8')
