s = open('docs/PROGRESS.md', encoding='utf8', newline='').read()
for a, b in (('| Expander on weak drum cells | +0.1 | -0.1 to -0.5 dB drums | out |', '| Expander on weak drum cells | 0 to +0.1 | -0.1 to -1.5 dB drums | out |'),
             ('| Vocal residue moved from melody (the word-timed mask family) | +0.07 | -0.6 to -1.8 dB vocals | out |', '| Vocal residue moved from melody (the word-timed mask family) | up to +0.1 | up to -1.8 dB vocals | out |'),
             ('| Low-band tonal cut, 60-250 Hz | -0.1 | up to -2.2 dB drums | out |', '| Low-band tonal cut, 60-250 Hz | 0 to -0.2 | up to -2.2 dB drums | out |'),
             ('A 10-song job takes about 8 hours here.', 'A 10-song job of 4-minute songs takes about 9 hours here, and longer at the Docker image\'s 4 threads.')):
    assert a in s, a
    s = s.replace(a, b)
open('docs/PROGRESS.md', 'w', encoding='utf8', newline='').write(s)
