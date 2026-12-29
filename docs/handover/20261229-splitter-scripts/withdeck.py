"""The same ``intros build`` command, with the deck saved beside each file (the DJ session's song check needs it)."""
import functools, sys
from djai.lean import cli, groove_build

groove_build.build_song = functools.partial(groove_build.build_song, deck=True)
cli.main(sys.argv[1:])
