def edit(p, pairs):
    s = open(p, encoding='utf8', newline='').read(); nl = '\r\n' if '\r\n' in s else '\n'
    for a, b in pairs:
        a, b = a.replace('\n', nl), b.replace('\n', nl)
        assert a in s, (p, a[:70])
        s = s.replace(a, b, 1)
    open(p, 'w', encoding='utf8', newline='').write(s)


edit('src/djai/lean/stems_local.py', [("""CPU only for now, about 13 minutes
per audio minute on 7 threads of a Core Ultra 7 155H shared with other work; the GPU test is deferred.""",
"""CPU only for now, 20 minutes per audio
minute on a full song (7 threads of a Core Ultra 7 155H shared with other work); the GPU test is deferred.""")])
edit('docs/PROGRESS.md', [("""Speed, CPU only: 430 s (BS-Roformer) + 360 s (Mega53) per audio minute on 7 threads of a Core Ultra 7 155H shared with other work, so about 13 minutes per audio minute, or 50 minutes for a 4-minute song. A 10-song job of 4-minute songs takes about 9 hours here, and longer at the Docker image's 4 threads.""",
"""Speed, CPU only, on 7 threads of a Core Ultra 7 155H shared with other work: a full 3:54 song through `separate` took 4683 s, so 20 minutes per audio minute. The 60 s windows read lower (430 s + 360 s per audio minute, about 13 minutes) on the bare model runs. A 10-song job of 4-minute songs takes about 13 hours here, and longer at the Docker image's 4 threads.

Use check: songs 19 and 06 rendered with local stems and with MVSEP stems, same flow. Critic 6.7 revise on both, 13 and 14 findings. `intro` "Vocal sounds inside 06's intro" reads 0.58 local, 0.57 MVSEP. MVSEP's render also has a click at 0:55.85 that the local one lacks. Song 19 used the lab's full-song runs with the clean-up but no vocal blend. This does not show the intro is clean: the critic does not measure bleed directly.""")])
