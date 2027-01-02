"""``bar_mend``: what is held while a song's maps are compared."""
from djai.lean import bar_mend


def test_a_map_that_has_lost_lets_go_of_its_audio_once_it_is_counted():
    """Each map holds the whole song and its parts, some 900 MB on a long one; only the best and the line are read again."""
    class Map:
        def __init__(self):
            self.mix, self.stems = object(), {"drums": object()}

    built = {"line": Map(), "followed": Map(), "quantised": Map()}
    counted = []

    def seen(song):
        assert song.mix is not None                  # counted while its audio is there
        counted.append(song)

    bar_mend._let_go(built, "quantised", seen)
    assert counted == [built["followed"]]
    assert built["followed"].mix is None and built["followed"].stems == {}
    assert built["line"].mix is not None and built["quantised"].stems
