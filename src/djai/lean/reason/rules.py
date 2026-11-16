"""The rulebook: what a join needs and why, as plain data. ``decide`` reads it and nothing else.

Each ``Rule`` says when, then, because, source and how sure we are. Pure logic: no audio, no rendering, no file reads
(the set's target shares come in on ``SetState``; ``chooser.targets`` reads them from ``reference_transitions.json``).

How a decision is made, in order:

1. Refusals. Any firing ``Refuse`` takes its techniques out, whatever its strength, and the strongest rule is the one named.
2. The set. ``family_cap`` and ``owner_cuts_count_together`` take out what the set has had enough of, given the previous choices.
3. Preferences. ``Prefer`` weights add up on what is left and the highest plays; a tie goes to ``TECHNIQUES`` order. Weights are
   judgement on top of the evidence and each says so. Owner rules never ``Prefer``: they refuse or require, so no sum can
   outvote them. Nothing left: ``last_resort_echo_cut``.
4. The rule named. The refusal, then the preference, strongest first, without which a different technique would have played.

A reading that isn't trusted says nothing: ``clash_trusted`` False is no clash, and a doubted line or word counts as the case
we can't afford to get wrong. Key never blocks alone (study rule 9), and a clash never moves the ranking: a trusted one
drops the bed's harmony, earns a semitone, or asks the set for another pairing. The scale is ``music.clash``'s ``rub``: the critic's
``clash`` has a floor of about 40 under any two songs, because its chord part saturates, so on it RUB_CLASH separated nothing.

Limits: scenario tests prove this logic, not that a join sounds good; only the owner's ear can say that. Measured numbers
come from 5 sets and 181 seams nobody listened to, with no house or techno; literature numbers are mostly 4/4 EDM. Every
score is a heuristic, never a probability.

Wanted, and left out because no source supports it: a clash number that means "too much" (none exists, Knowledge 2), so Plan 4's
"then shorten the overlap" has no rule yet; a length
for each overlap by genre (no genre fact, and no bar limit for instrumental over instrumental, Knowledge 6); which filter
direction suits which join (filter share is not evidence, Study 9); a riser or sweep level in dB (none exists, Knowledge 13);
when a drop swap's kick gap should be 1, 2 or 3 bars (Study 3 gives only the range); how far a doubted hook, chord or word
must be doubted (the bools come from ``reason.song``, ``reason.harmony``, ``reason.words``); rap against sung vocals at a
seam (sourced in Knowledge 8, but no fact tells them apart).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

OWNER, MEASURED, PRACTITIONER, PROVISIONAL = "owner", "measured", "practitioner", "provisional"
STRENGTHS = (OWNER, MEASURED, PRACTITIONER, PROVISIONAL)

TECHNIQUES = ("big_gap", "drop_swap", "quick_cut", "filter_fade", "short_blend", "long_blend")     # tie order
BLENDS = ("short_blend", "long_blend")
CUTS = ("big_gap", "drop_swap", "quick_cut", "filter_fade", "tempo_cut")     # nothing overlaps
CHOPS = ("big_gap", "drop_swap", "quick_cut")     # the voice stops at the bar line: a fade or a blend lets a word go, these cut it


def cuts_voice(technique: str, pickup_gated: bool) -> bool:
    """Would this move stop an outgoing voice that is still sounding at the handover? A hard cut stops it at the bar line. Any move
    that lands the incoming line on the handover also fades the outgoing voice out for that line's pickup
    (``mix.overlap._pickup_gate``, 60 ms), whatever the technique: only a move that plays an intro first leaves the word alone."""
    return technique in CHOPS or pickup_gated

FAMILY = {"tempo_cut": "quick_cut"}     # the old cut counts as a cut; every other technique is its own family

# Long play's measured shares: ``reference_transitions.json`` ``club_long_play``. Filter share is not evidence (Study 9) and big
# gap has its own measured rate (Study 5), so those two are first guesses. Passed in for any other style.
LONG_PLAY = {"long_blend": 0.552, "short_blend": 0.31, "quick_cut": 0.138, "drop_swap": 0.069, "filter_fade": 0.1, "big_gap": 0.1}

BLEND_MAX_BPM = 10.05        # DJAI-053: 10 BPM, 0.05 for rounding
BLEND_MAX_GAP_PCT = 8.0      # Study 5: 13 of 14 measured seams over this pull the drums
BIG_GAP_MIN_PCT = 5.0        # practitioners' 5 % rule (Study 8); 86.1 % of tracks move under it (Kim 2020)
FLAT_GAP_PCT = 3.0           # Study rule 8: 106 of 141 steady seams
FAMILY_CAP = 0.60            # critic rule one_shape: reference maximum 57 %
ENTRY_PEAK_DB = 3.0          # Study 3: drop swap lands within 3 dB of its next 16-bar peak
QUICK_ENTRY_DB = 6.0         # Lund: half of listeners adjust at -6 LU, on abrupt broadcast changes, not DJ sets. Provisional
STEMS_MIN_DROP_DB = 6.0      # first guess: 3.6-20.8 dB on 6 songs of new10, and a guitar's attacks count too
BED_COUPLING_DIRTY = 0.3     # ``ears.introcheck``: owner's "not clean" 0.40, fine 0.04. Provisional, 2 songs
RUB_CLASH = 40.0             # first guess on ``rub``: the key's worst chords (22) plus half the chroma part (15) is about here. No listener has rated it
BED_OUT_CLASH = 50.0         # first guess, same scale
SHIFT_MIN_DROP = 12.0        # first guess, same scale
SHIFT_MAX_SEMITONES = 1      # Kim 2020: 94.3 % of transposed tracks moved one semitone; Plan 4
BASS_IN_BARS = 2             # Study rule 3 reads the incoming bass over its first 2 bars
BASS_HOLE_DB = 15.0          # first guess: B's low end without its bass this far under the song's: no kick there, so a hole
BASS_RUN_MAX = 2             # first guess: joins running that hold their bass. The study's 38-72 % of seams, and Study rule 1: the seam changes shape
HOLD_LEAVE_DB = 1.0          # Study rule 7: zone median 0 to -0.9 LU, so what is held stops this short of the mix it stands in for
HOLD_LIFT_MAX_DB = 6.0       # first guess: held parts sat 2-8 dB under the mix on new10's stems
GRID_TRUST = 0.5             # first guess, as ``reason.predict.TRUST_MIN``: a bar the grid scores under this can't be locked to
HOOK_TRUST = 0.7             # first guess: the hook reading's 15 of 20 passes, and it must also land in the chorus this edit opens on
SCRATCH_STYLE = "battle"     # the one kind of set a scratch may play in until the owner approves one by ear (DJAI-155)

# Weights: nothing measures how much one reason is worth against another, so every one of these is a first guess.
TARGET_WEIGHT = 1.5          # per unit of share away from the target
BIG_GAP_WEIGHT = 1.0
RIDE_WEIGHT = -0.5
REPEAT_WEIGHT = -0.5
SAME_WORD_WEIGHT = 1.0
LOOSE_WORD_WEIGHT = 0.5


@dataclass
class JoinFacts:
    """What a DJ knows walking up to one join. ``*_trusted``: whether that reading may drive a decision. Defaults: line and
    stem readings measured straight off the decks are trusted until ``reason.song`` says otherwise; the tempo grid, hook and harmony
    must be vouched for (hook 15 of 20, chord root 71 %, key 72 %; a blend on a wrong grid is the top curator mark), so an unknown
    one counts as not trusted: it cannot force a decision, and the blends wait."""
    a: str
    b: str
    gap_pct: float                 # tempo gap in the best relation (half and double time count as one pulse)
    gap_bpm: float
    relation: str                  # direct, half, double
    same_meter: bool
    exit_line_clean: bool          # the outgoing song is not mid-word at its last bar line
    b_has_line: bool               # the incoming song sings in its first bar
    pickup_s: float
    entry_db: float                # incoming first 4 bars against the outgoing song's last 8
    entry_peak_db: float           # incoming first 4 bars against the peak of its next 16
    hook_at_entry: bool            # its first section is a chorus, by the edit plan
    a_has_kick: bool               # outgoing low end in its last bar, against its bars before
    hold: str | None               # what can stay on the way out: "vocal", "melody" or None
    stems_drop_db: float | None    # how much of the percussive level the stems take away; None: no stems
    a_bars: int                    # bars from the outgoing song's cue to its exit
    b_bars: int
    clash: float | None = None     # ``music.clash``'s rub of the last 8 outgoing bars against the last 8 intro bars
    clash_shift: tuple[int, float] | None = None   # the best semitones on the incoming side and the clash there
    clash_trusted: bool = False    # ``reason.harmony``
    hook_trusted: bool = False     # ``reason.song``
    tempo_trusted: bool = False    # an unknown grid is not a trusted one: a blend on a wrong grid is the top curator mark
    exit_line_trusted: bool = True
    b_line_trusted: bool = True
    stems_trusted: bool = True
    word_link: str | None = None   # ``reason.words``: None, same_word, rhyme or chained
    a_bpm: float | None = None           # the outgoing song's exit tempo and the incoming song's entry tempo (BPM); None: not known
    b_bpm: float | None = None
    exit_on_chorus: bool | None = None   # the outgoing song's last bar is in a chorus; None: not known
    bed_coupling: float | None = None    # ``intro.drum_vocal_coupling`` of the incoming bed's donor bars; None: not known
    b_kick_db: float | None = None       # incoming low end without its bass over its first bars, against with it over the next 8; None: no stem
    hold_gap_db: float = 0.0             # the outgoing mix over what would be held, last 4 bars


@dataclass(frozen=True)
class SetState:
    """The set so far: what the join before it chose, and what the set is after. Decisions stay deterministic on these."""
    previous: tuple[str, ...] = ()              # the technique chosen on each join before this one
    total_joins: int | None = None              # None: no cap yet
    want: Mapping[str, float] = field(default_factory=lambda: LONG_PLAY)
    use_bridges: bool = False
    use_bridge_beat: bool = False               # DJAI-297: the bridge beat (``bridge_beat``) on tempo gaps it covers; off
    rejected: tuple[str, ...] = ()              # techniques the dry run (``reason.predict``) said would break an owner rule on this join

    def used(self, family: str) -> int:
        return sum(FAMILY.get(t, t) == family for t in self.previous)

    @property
    def last(self) -> str | None:
        return next((FAMILY.get(t, t) for t in reversed(self.previous) if t != "bridge"), None)

    @property
    def cap(self) -> int | None:
        return None if self.total_joins is None else max(1, int(FAMILY_CAP * self.total_joins))


@dataclass(frozen=True)
class Refuse:
    techniques: tuple[str, ...] | Callable[[SetState, list[str]], tuple[str, ...]]


@dataclass(frozen=True)
class Prefer:
    weights: Mapping[str, float] | Callable[[SetState], Mapping[str, float]]


@dataclass(frozen=True)
class Require:
    constraint: str
    only: tuple[str, ...] | None = None    # None: whatever plays


@dataclass(frozen=True)
class Choose:
    technique: str


@dataclass(frozen=True)
class Rule:
    id: str
    when: Callable[[JoinFacts], bool]
    then: Refuse | Prefer | Require | Choose
    because: str
    source: str
    strength: str


@dataclass(frozen=True)
class Decision:
    technique: str
    rule: str                      # the rule that made it this technique
    fired: tuple[str, ...]         # every rule that applied, strongest first
    refused: Mapping[str, str]     # technique: the rule that refused it
    constraints: tuple[str, ...]   # what must hold of the render
    semitones: int
    reason: str                    # one plain sentence
    ranked: Mapping[str, Mapping]  # technique: its score and what made it


# --------------------------------------------------------------------------- what the facts mean once doubt is counted
def _singing(f: JoinFacts) -> bool:
    """A doubted last word counts as still singing: a chopped word is the mistake we can't take back."""
    return not f.exit_line_clean or not f.exit_line_trusted


def has_line(f: JoinFacts) -> bool:
    return f.b_has_line and f.b_line_trusted


def _gap(f: JoinFacts) -> float | None:
    return f.gap_pct if f.tempo_trusted else None


def _clash(f: JoinFacts) -> float | None:
    return f.clash if f.clash_trusted else None


def shift_earned(f: JoinFacts) -> bool:
    c = _clash(f)
    return (c is not None and f.clash_shift is not None and abs(f.clash_shift[0]) <= SHIFT_MAX_SEMITONES and c >= RUB_CLASH
            and c - f.clash_shift[1] >= SHIFT_MIN_DROP)


def _clash_left(f: JoinFacts) -> float | None:
    """The clash that stays after any shift that has earned its place."""
    return f.clash_shift[1] if shift_earned(f) else _clash(f)


def bed_out(f: JoinFacts) -> bool:
    return (_clash(f) or 0.0) >= BED_OUT_CLASH


def _rubs(f: JoinFacts) -> bool:
    left = _clash_left(f)
    return left is not None and left >= RUB_CLASH


def _always(f: JoinFacts) -> bool:
    return True


def bass_waits(f: JoinFacts) -> bool:
    return f.b_kick_db is not None and f.b_kick_db > -BASS_HOLE_DB


# --------------------------------------------------------------------------- what the set says
def _target_mix(s: SetState) -> dict[str, float]:
    done = len(s.previous)
    return {t: round(TARGET_WEIGHT * (s.want.get(t, 0.0) - (s.used(t) / done if done else 0.0)), 2) for t in TECHNIQUES}


def _same_as_last(s: SetState) -> dict[str, float]:
    return {s.last: REPEAT_WEIGHT} if s.last else {}


def _dry_run_rejected(s: SetState, open_: list[str]) -> tuple[str, ...]:
    return tuple(t for t in open_ if t in s.rejected)


def _capped(s: SetState, open_: list[str]) -> tuple[str, ...]:
    return () if s.cap is None else tuple(t for t in open_ if s.used(FAMILY.get(t, t)) >= s.cap)


def _cuts_over(s: SetState, open_: list[str]) -> tuple[str, ...]:
    if s.cap is None or sum(t in CUTS for t in s.previous) < s.cap or not set(open_) & set(BLENDS):
        return ()
    return tuple(t for t in open_ if t in CUTS)


# --------------------------------------------------------------------------- the book
BRIDGE = Rule("owner_bridge_only_on_request", lambda f: f.gap_bpm > BLEND_MAX_BPM, Choose("bridge"),
              "A generated bridge was asked for on this set, and the gap is too wide to blend.",
              "DJAI-091 asks for them, DJAI-144 note 5 called the one he heard horrible, Plan 5 stopped them as a default", OWNER)
def _bridge_beat_fits(f: JoinFacts) -> bool:
    """The bridge beat covers this gap: over the blend limit and inside a ride its design table allows (10-50 BPM with a
    ride of at most 8 bars inside the lessons' rates, ``bridge_beat.choose_method``)."""
    if f.gap_bpm <= BLEND_MAX_BPM or not f.a_bpm or not f.b_bpm:
        return False
    from ..bridge_beat import choose_method      # deferred: the bridge beat pulls scipy and its own judge
    return bool(choose_method(f.a_bpm, f.b_bpm).get("bridge"))


BRIDGE_BEAT = Rule("owner_bridge_beat_on_request", _bridge_beat_fits, Choose("bridge_beat"),
                   "The bridge beat was switched on for this set, and the gap is too wide to blend but inside its ride.",
                   "DJAI-285 asks for it, DJAI-295 heard v1 as good with a loudness drop, DJAI-297: off until he approves", OWNER)
LAST_RESORT = Rule("last_resort_echo_cut", _always, Choose("tempo_cut"),
                   "Every other move is ruled out here, so the outgoing song echoes out and the next one drops on the beat.",
                   "DJAI-144 part 0: echo-out and drop is the default without a bridge; Study 5: practitioners report echo bridges",
                   PRACTITIONER)

RULEBOOK: tuple[Rule, ...] = (
    BRIDGE,
    # ----------------------------------------------------------------- the owner: must hold
    Rule("owner_no_cut_mid_word", _singing, Refuse(CHOPS),
         "The outgoing song is still singing at its last bar line, so a cut would chop the word.",
         "DJAI-004; Knowledge 8 and 11: mid-vocal is 6.52 % of curator marks", OWNER),
    Rule("owner_no_two_voices", lambda f: f.b_has_line and _singing(f) and f.pickup_s > 0, Refuse(TECHNIQUES),
         "The outgoing song is still singing into the next song's pickup, and two voices must never meet, so any move would chop that word.",
         "DJAI-004, never chop a word; Study 9 neither supports nor refutes it, and the owner decides", OWNER),
    Rule("owner_blend_within_10_bpm", lambda f: f.tempo_trusted and f.gap_bpm > BLEND_MAX_BPM, Refuse(BLENDS),
         "The songs are over 10 BPM apart, past the limit the owner set for a blend.", "DJAI-053, DJAI-073", OWNER),
    Rule("owner_instrumental_on_instrumental", lambda f: f.hold != "vocal", Refuse(("long_blend",)),
         "Nothing sings over the last bars, so 8 bars would be instrumental with instrumental, which the owner called extremely random.",
         "DJAI-144 note 5, DJAI-054: the overlap is an instrumental intro under a vocal; critic limit 8 bars, provisional", OWNER),
    Rule("owner_dirty_bed", lambda f: f.bed_coupling is not None and abs(f.bed_coupling) >= BED_COUPLING_DIRTY, Refuse(BLENDS),
         "The next song's drum loop is not clean, and a blend would play it under the outgoing song.",
         "DJAI-144 notes 2 and 4, DJAI-013; threshold from 2 songs, provisional", OWNER),
    Rule("owner_dirty_bed_no_intro", lambda f: f.bed_coupling is not None and abs(f.bed_coupling) >= BED_COUPLING_DIRTY and not has_line(f),
         Refuse(("filter_fade",)), "The next song would open on its dirty drum loop with no line to land on.", "DJAI-144 note 4, DJAI-013", OWNER),
    Rule("owner_dry_run_rejected", _always, Refuse(_dry_run_rejected),
         "Worked through bar by bar on the numbers, the plan would break an owner rule, so the next choice plays.",
         "Plan 4: plans that double the bass or stack voices are rejected before audio; DJAI-004, DJAI-058", OWNER),
    Rule("owner_no_scratch_until_heard", _always, Require("no_scratch"),
         "No scratch plays until the owner has approved one by ear, except in a battle set.", "DJAI-155; docs/SCRATCH-KNOWLEDGE.md", OWNER),
    Rule("owner_effects_end_on_the_one", _always, Require("effects_end_on_the_one"),
         "Any effect ends exactly on the one, so the count of the next section stays clean.", "DJAI-058", OWNER),
    Rule("owner_effects_under_the_music", _always, Require("effects_under_the_music", ("short_blend", "long_blend", "tempo_cut")),
         "A sweep or riser is flavour under the music, not something that jumps out.", "DJAI-144 note 3, DJAI-085; Knowledge 13; no dB is sourced", OWNER),
    Rule("owner_level_holds", _always, Require("level_holds"),
         "The level holds through the join, with no drop before the next song and no jump after it.",
         "DJAI-144 notes 1 and 2, DJAI-057, DJAI-068; Study rule 7", OWNER),
    Rule("owner_last_bar_is_chorus", lambda f: f.exit_on_chorus is False, Require("exit_must_move_to_chorus"),
         "Every song ends its turn on the chorus, and no technique can fix an exit that doesn't.", "DJAI-090, DJAI-069, Plan 4", OWNER),
    Rule("owner_bass_cross_by_bar_7", _always, Require("bass_crosses_by_bar_7", ("long_blend",)),
         "On 8 bars the bass knobs cross like a DJ mixer, and by bar 7 all the bass is the next song's.",
         "DJAI-055, stronger than Study rule 3 where the incoming bass often waits for the handover", OWNER),
    Rule("owner_one_bass", _always, Require("one_bass_at_a_time", BLENDS),
         "Never two basses together.", "DJAI-068, DJAI-055; Study rule 4; Knowledge 4", OWNER),
    Rule("owner_no_ride_no_generated_kit", _always, Require("no_ride_no_generated_kit", ("big_gap", "tempo_cut")),
         "No tempo ride and no generated kit across a gap, because the owner heard that as horrible.", "DJAI-144 note 5; Study 5", OWNER),
    Rule("owner_half_time_counts_native_bars", lambda f: f.relation != "direct", Require("count_native_bars", BLENDS),
         "In half or double time the bars are counted in each song's own bars, so the join still ends with the chorus.", "DJAI-076, DJAI-073", OWNER),
    Rule("owner_cuts_count_together", _always, Refuse(_cuts_over),
         "The set has had its share of joins with nothing overlapping, and a live DJ set is more than cuts while a blend can still play.",
         "DJAI-002; cap from critic rule one_shape", OWNER),
    # ----------------------------------------------------------------- measured: the study and the literature
    Rule("tempo_unsure_no_blend", lambda f: not f.tempo_trusted, Refuse(BLENDS),
         "We can't trust the tempo reading here, and a blend on a wrong grid is the fault listeners mark most.",
         "Knowledge 11: beats misaligned 15.22 %, the top curator mark (Bittner); Study 2: unsteady trackers", MEASURED),
    Rule("blend_over_8pct", lambda f: f.tempo_trusted and f.gap_pct > BLEND_MAX_GAP_PCT, Refuse(BLENDS),
         "The tempo gap is over 8 %, where a blend means a ride and references let the beat go.", "Study 5: 13 of 14; DJAI-144 note 5", MEASURED),
    Rule("no_line_to_land_on", lambda f: not has_line(f), Refuse(("big_gap", "quick_cut")),
         "The next song has no line to land on in its first bar that we can trust.", "Study 5: 11 of 14 land on its vocal; Study 10", MEASURED),
    Rule("big_gap_needs_stems", lambda f: f.stems_drop_db is None, Refuse(("big_gap",)),
         "There are no drum and bass stems on the outgoing bars to pull.", "Study 5: 13 of 14 pull the drums", MEASURED),
    Rule("hook_not_trusted", lambda f: f.hook_at_entry and not f.hook_trusted, Refuse(("drop_swap",)),
         "We can't trust where the hook is, and a drop swap lives or dies on landing it.", "Plan step 7: hook location right on 15 of 20; Study 10", MEASURED),
    Rule("hook_not_at_entry", lambda f: not f.hook_at_entry, Refuse(("drop_swap",)),
         "The next song does not open on a chorus in this edit, so there is no reliable hook to land.", "Study 3, Study 10", MEASURED),
    Rule("drop_swap_under_peak", lambda f: f.entry_peak_db < -ENTRY_PEAK_DB, Refuse(("drop_swap",)),
         "Its hook lands under its next peak, so the drop would not pay off.", "Study 3: within 3 dB of its next 16-bar peak; Knowledge 10", MEASURED),
    Rule("no_kick_to_take_out", lambda f: not f.a_has_kick, Refuse(("drop_swap",)),
         "The outgoing song has no kick in its last bars to take out.", "Study 3: kick gap 1-3 bars before the seam", MEASURED),
    Rule("family_cap", _always, Refuse(_capped),
         "This family has had its share of the set, and no reference set puts over 60 % of its joins in one shape.",
         "Study 9 rule one_shape: reference maximum 57 %", MEASURED),
    Rule("big_gap_over_8pct", lambda f: (_gap(f) or 0.0) > BLEND_MAX_GAP_PCT, Prefer({"big_gap": BIG_GAP_WEIGHT}),
         "The tempo gap is over 8 %, and 13 of 14 measured seams pull the drums and let the beat go.",
         "Study 5, Plan 4; the weight is a first guess", MEASURED),
    Rule("ride_on_a_long_blend", lambda f: (_gap(f) or 0.0) > FLAT_GAP_PCT, Prefer({"long_blend": RIDE_WEIGHT}),
         "The tempo gap is over 3 %, so a blend has to ride, and 8 bars carry that ride for longer than 4.",
         "Study rule 8: 106 of 141 steady seams are flat; the weight is a first guess", MEASURED),
    Rule("same_as_last_join", _always, Prefer(_same_as_last),
         "The seam should change shape from join to join, so the shape just played waits.", "Study rule 1; the weight is a first guess", MEASURED),
    Rule("target_mix", _always, Prefer(_target_mix),
         "This shape is the one furthest under what a long-play set plays.", "Study 1 and 3, reference_transitions.json; the weight is a first guess", MEASURED),
    Rule("hold_tempo_flat", lambda f: (_gap(f) or 0.0) <= FLAT_GAP_PCT, Require("hold_tempo_flat", BLENDS),
         "The gap is small enough to hold the tempo flat at the seam.", "Study rule 8, Plan 4", MEASURED),
    Rule("exit_low_end_first", _always, Require("exit_low_end_first", BLENDS),
         "The outgoing song leaves on its voice, with its low end gone 2 bars before it goes.", "Study rule 2: bass -18 to -33 dB at exit, Plan 4", MEASURED),
    Rule("bass_on_the_handover", _always, Require("bass_on_the_handover", ("short_blend",)),
         "In 4 bars there is no time to cross, so the next song's bass waits for the handover.", "Study rule 3: incoming bass 12+ dB down in 38-72 %", MEASURED),
    Rule("incoming_bass_waits", bass_waits, Require("incoming_bass_waits", ("big_gap", "quick_cut", "filter_fade", "short_blend")),
         "The next song's kick takes over at the handover, and its bass stem stays down for 2 bars so two low ends never meet.",
         "Study rule 3: first 2 bars -7 to -34 dB, 12+ dB down in 38-72 %. Not on 8 bars, where DJAI-055 has the bass crossed by bar 7", MEASURED),
    Rule("big_gap_hold_comes_up", lambda f: f.hold is not None and f.hold_gap_db > HOLD_LEAVE_DB, Require("hold_comes_up", ("big_gap",)),
         "As the drums and bass leave, what stays comes up by what it lacks, so the level holds on the way out.",
         "DJAI-057, DJAI-068, Study rule 7; 6 dB is a first guess", MEASURED),
    Rule("big_gap_lands_near_the_fall", _always, Require("lands_near_the_fall", ("big_gap",)),
         "The next song lands at most 3 LU over the last seconds of the fall and comes back slowly, as that fall is what the ear compares it to.",
         "Study 7: step p90 under 4.8; 35 -> 33 rose 7.8 LU in 4 s with a 0.5 LU step", MEASURED),
    Rule("short_breath_with_nothing_to_hold", lambda f: f.hold is None, Require("short_breath", ("big_gap",)),
         "With nothing to hold across the gap, the breath stays one bar.", "Study 5: 8 of 14 let everything fall; 2 bars of 35 -> 33 measured a 10 LU jump back in", MEASURED),
    # ----------------------------------------------------------------- practitioners
    Rule("big_gap_under_5pct", lambda f: f.tempo_trusted and f.gap_pct < BIG_GAP_MIN_PCT, Refuse(("big_gap",)),
         "The tempo gap is under 5 %, so the tempo can simply hold.", "Study 8: the 5 % rule, single source; Knowledge 7", PRACTITIONER),
    Rule("different_meters", lambda f: not f.same_meter, Refuse(BLENDS),
         "The songs are in different meters, so the bars don't lie on each other.", "DJAI-073 engine decision; Knowledge 1", PRACTITIONER),
    Rule("too_short_for_8_bars", lambda f: min(f.a_bars, f.b_bars) < 8, Refuse(("long_blend",)),
         "A song here is too short for 8 bars.", "Knowledge 9: length follows the open space", PRACTITIONER),
    Rule("too_short_for_4_bars", lambda f: min(f.a_bars, f.b_bars) < 4, Refuse(("short_blend",)),
         "A song here is too short for 4 bars.", "Knowledge 9: length follows the open space", PRACTITIONER),
    LAST_RESORT,
    # ----------------------------------------------------------------- provisional: a first guess at the value
    Rule("stems_not_trusted", lambda f: not f.stems_trusted, Refuse(("big_gap",)),
         "We can't trust the stems here, and a big gap with drums left in it is the first thing the ear catches.", "Study 5; DJAI-107", PROVISIONAL),
    Rule("big_gap_stems_bleed", lambda f: f.stems_drop_db is not None and f.stems_drop_db < STEMS_MIN_DROP_DB, Refuse(("big_gap",)),
         "The stems barely take the drums out, which means they bleed.", "Study 5; 6 dB is a first guess from 6 songs of new10", PROVISIONAL),
    Rule("cut_drops_the_floor", lambda f: f.entry_db < -QUICK_ENTRY_DB, Refuse(("quick_cut",)),
         "The next song's line sits so far under the outgoing chorus that a cut would drop the floor.",
         "Knowledge 12: half adjust at -6 LU (Lund), broadcast, not DJ sets", PROVISIONAL),
    Rule("word_link_same_word", lambda f: f.word_link == "same_word", Prefer({"quick_cut": SAME_WORD_WEIGHT}),
         "The last word of this song is the first word of the next, so hand it straight over.", "Study 6: 3Style's link, little sign in long play; the weight is a first guess", PROVISIONAL),
    Rule("word_link_loose", lambda f: f.word_link in ("rhyme", "chained"), Prefer({"quick_cut": LOOSE_WORD_WEIGHT}),
         "The words link across the join, so a cut lets the link be heard.", "Study 6 and 10: a hint, not a guarantee; the weight is a first guess", PROVISIONAL),
    Rule("hand_over_word_in_time", lambda f: f.word_link is not None, Require("hand_over_within_a_quarter_second", ("quick_cut",)),
         "A word link only reads if the hand-off is within a quarter second.", "Study 10: 0.25 s, Plan 4", PROVISIONAL),
    Rule("try_another_pairing", _rubs, Require("try_another_pairing"),
         "When chords rub, another song order comes before anything done at the join.", "Plan 4, Knowledge 11: listeners blame the pairing first", PROVISIONAL),
    Rule("bed_out_on_a_clash", bed_out, Require("bed_harmony_out", BLENDS),
         "The harmonies clash, so the intro plays only drums and percussion under the outgoing voice.", "DJAI-113 for the direction; 50 is a first guess, no listener has rated the scale", PROVISIONAL),
    Rule("semitone_shift_earned", shift_earned, Require("shift_semitone", BLENDS),
         "A semitone on the next song takes most of the rub away, which is worth a small stretch.",
         "Plan 4; Knowledge 2: 94.3 % of transpositions are one semitone (Kim 2020); 40 and 12 are first guesses", PROVISIONAL),
    Rule("land_on_the_intro", lambda f: not has_line(f), Require("land_on_the_intro", ("filter_fade",)),
         "With no line to land on, the fade runs into the end of the intro.", "Study 10; bars are the cut's own, a first guess", PROVISIONAL),
    Rule("kick_out_last_bar", lambda f: f.a_has_kick, Require("kick_out_last_bar", ("quick_cut",)),
         "The kick comes out for the last bar so the cut lands clean.", "Study 10; one bar is a first guess inside Study 3's 1-3", PROVISIONAL),
)
RULEBOOK = tuple(sorted(RULEBOOK, key=lambda r: STRENGTHS.index(r.strength)))
BY_ID = {r.id: r for r in RULEBOOK}


# --------------------------------------------------------------------------- deciding
def _choose(fired: list[Rule], s: SetState) -> tuple[str | None, dict[str, str], dict[str, dict]]:
    """(the technique these rules leave, what each refused, every technique's score)."""
    refused: dict[str, str] = {}
    scores: dict[str, dict] = {t: {"score": 0.0, "parts": {}} for t in TECHNIQUES}
    for pass_set in (False, True):
        for r in fired:
            if isinstance(r.then, Refuse) and callable(r.then.techniques) == pass_set:
                ts = r.then.techniques(s, [t for t in TECHNIQUES if t not in refused]) if pass_set else r.then.techniques
                for t in ts:
                    refused.setdefault(t, r.id)
    for r in fired:
        if isinstance(r.then, Prefer):
            for t, w in (r.then.weights(s) if callable(r.then.weights) else r.then.weights).items():
                if w and t in scores:
                    scores[t]["parts"][r.id] = w
                    scores[t]["score"] = round(scores[t]["score"] + w, 2)
    open_ = [t for t in TECHNIQUES if t not in refused]
    return max(open_, key=lambda t: scores[t]["score"]) if open_ else None, refused, scores


def _decisive(fired: list[Rule], s: SetState, winner: str) -> Rule:
    """The refusal, then the preference, strongest first, without which a different technique would have played."""
    for kind in (Refuse, Prefer):
        for r in fired:
            if isinstance(r.then, kind) and _choose([x for x in fired if x is not r], s)[0] != winner:
                return r
    parts = _choose(fired, s)[2][winner]["parts"]      # nothing else could play: name what spoke loudest for it
    return next(r for r in fired if r.id == max(parts, key=parts.get, default="target_mix"))


def scratch_rule(style: str, proposal: dict) -> dict:
    """Whether ``scratch.scratch_decision``'s proposal plays. Off unless the set is battle style: nobody has heard one and the owner
    hasn't approved one by ear (DJAI-155). Off still says what it would have chosen, for his ear."""
    if style == SCRATCH_STYLE:
        return proposal
    return {"use": False, "because": BY_ID["owner_no_scratch_until_heard"].because, "would_choose": proposal}


def decide(f: JoinFacts, s: SetState = SetState()) -> Decision:
    """What this join plays, every rule behind it, and why, in a sentence."""
    fired = [r for r in RULEBOOK if not isinstance(r.then, Choose) and r.when(f)]
    winner, refused, scores = _choose(fired, s)
    active = [r for r in fired if not isinstance(r.then, Refuse) or r.id in refused.values()]
    if s.use_bridge_beat and BRIDGE_BEAT.when(f):
        winner, top = "bridge_beat", BRIDGE_BEAT
        active.insert(0, BRIDGE_BEAT)
    elif s.use_bridges and BRIDGE.when(f):
        winner, top = "bridge", BRIDGE
        active.insert(0, BRIDGE)
    elif winner is None:
        winner, top = "tempo_cut", LAST_RESORT
        active.append(LAST_RESORT)
    else:
        top = _decisive(fired, s, winner)
    active = [r for r in active if not isinstance(r.then, Require) or r.then.only is None or winner in r.then.only]
    constraints = tuple(r.then.constraint for r in active if isinstance(r.then, Require))
    label = winner.replace("_", " ").capitalize()
    reason = f"{label} because {top.because[0].lower()}{top.because[1:-1]}"
    if "exit_must_move_to_chorus" in constraints:
        reason += ", and the edit must still move this song's exit onto its chorus"
    return Decision(technique=winner, rule=top.id, fired=tuple(r.id for r in active), refused=refused, constraints=constraints,
                    semitones=f.clash_shift[0] if "shift_semitone" in constraints else 0, reason=reason + ".", ranked=scores)
