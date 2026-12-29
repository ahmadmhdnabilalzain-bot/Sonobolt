"""The self-hosted stem splitter: Mega53 alone, per song an instrumental (the song less the vocals) and the beat and bass.

``model`` loads and runs the network; ``cleaning`` turns its heads into the parts; ``pipeline`` does whole songs and
windows and writes the files. The web and queue layers are separate modules on top. Weights: the author's own words say
MIT, training audio not fully his (third_party/bs-roformer/NOTICE.md); no other model is used.
"""
