"""Groundwork for generated layers, written after reading four public generation projects as lessons (DJAI-299).

* ``leadsheet``  - melody, chords and drums on one tempo-free 16th-note grid; MIDI in and out; a plain audition render.
                   What a later generator is told, and what a person can open in a DAW and correct first.
* ``gridlock``   - pull a generated or re-timed layer onto a reference bar grid, anchor by anchor, and say when it cannot be done.
* ``watermark``  - our own keyed spread-spectrum mark for the delivered mix: the job's invoice number (DJAI-301), no model, no weights.
* ``marking``    - applies it to the master between the limiter and the MP3 encode; off unless ``DJAI_WATERMARK=1``.

Nothing here downloads or loads a model, and nothing needs a GPU. Every estimate states its method and limits in its module;
none of it has been listened to. See ``docs/generative/README.md`` and ``docs/research/generative-LESSONS.md``.
"""
