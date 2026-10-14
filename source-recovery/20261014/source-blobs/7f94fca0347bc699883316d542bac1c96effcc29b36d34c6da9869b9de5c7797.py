"""Inactive natural diagnostic observer over original saved component assets.

Reuses the union clock kernel; never converts observed cycles to certified bars.
Existing prepared_set.experiment handles this observer's unsupported outcome.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
import importlib
import time
from pathlib import Path

RATE = 44100
BLOCKERS = (
    "physical meter/beat unit and downbeat truth are unqualified",
    "phrase entry and musical beat/downbeat phase are unqualified",
    "selected accompaniment residual voice absence is unqualified",
    "full original dry/wet vocal ownership and protected word intervals are unknown",
    "full requested-duration original occurrence allocation is unresolved",
    "executed natural waveform tempo/pitch/phase and final PCM are unqualified",
)


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


class ConditionalPreparedObserver:
    """Bound callable for the existing observe_entry_evidence interface.

    Instantiate only inside the real proposed union source environment. No
    package alias or lifecycle patch is installed here. The caller keeps the
    request/report/context authority and publishes the returned observation.
    """
    def __init__(self, preparation_reference, context, *, implementation_references,
                 native_coordinate_qualification_reference):
        from djai.automatic_analysis import _queue_file_identity
        tempo_clock=importlib.import_module("djai.prepared_set.tempo_clock")
        render_set=importlib.import_module("djai.prepared_set.render_set")
        controller=importlib.import_module("djai.mix_controller")
        self.identity = _queue_file_identity
        self.ramp = tempo_clock._ramp
        self.tempo_module = tempo_clock
        self.context = context
        self.context_identity = (context.started,context.deadline,context.clock,
            context._supervisor_guard,context.memory_mib,context.available_floor_mib)
        if (context.deadline != context.started+600 or context.memory_mib != 3072
                or context.available_floor_mib != 256):
            raise ValueError("Original600/3072/256 context is required; no reset.")
        self.proofs = {}
        expected_modules = {"tempo_clock":tempo_clock,"render_set":render_set,
                            "mix_controller":controller}
        if set(implementation_references) != set(expected_modules):
            raise ValueError("Exactly the genuine union clock/renderer/controller references are required.")
        self.implementations = deepcopy(implementation_references)
        for name,module in expected_modules.items():
            row=implementation_references[name]
            if str(Path(module.__file__).resolve()) != row["path"]:
                raise ValueError("Loaded proposed execution module differs from held source.")
            self.retain(row)
        self.preparation_reference=deepcopy(preparation_reference)
        self.retain(preparation_reference)
        path=Path(preparation_reference["path"])
        if preparation_reference["bytes"] > 16*1024**2:
            raise ValueError("Preparation metadata exceeds16MiB; no truncation.")
        raw=path.read_bytes()
        if (len(raw),hashlib.sha256(raw).hexdigest()) != (preparation_reference["bytes"],preparation_reference["sha256"]):
            raise ValueError("Original preparation body changed.")
        self.preparation=json.loads(raw)
        self.preparation_seal=encoded(self.preparation)
        p=self.preparation
        if (p.get("schema") != "natural-pair-saved-entry-preparation-v1"
                or p.get("status") != "conditional_prepared_entries_and_planner_abstention"
                or p.get("entry_eligible") is not False or p.get("render_authorized") is not False
                or p.get("production_activation") is not False or p.get("render_count") != 0
                or p.get("new_worker_calls") != 0 or len(p.get("source_entries",[])) != 2):
            raise ValueError("Original conditional two-source preparation required.")
        for row in p["source_entries"]:
            entry=row.get("prepared_entry")
            if entry is not None:self.retain(entry["asset_reference"])
        self.coordinate_reference = deepcopy(native_coordinate_qualification_reference)
        self.retain(self.coordinate_reference)
        if self.coordinate_reference["bytes"] > 1024**2:
            raise ValueError("Coordinate qualification metadata exceeds1MiB.")
        coordinate_raw = Path(self.coordinate_reference["path"]).read_bytes()
        if (len(coordinate_raw),hashlib.sha256(coordinate_raw).hexdigest()) != (self.coordinate_reference["bytes"],self.coordinate_reference["sha256"]):
            raise ValueError("Original decoded-coordinate qualification changed.")
        self.coordinate_qualification = json.loads(coordinate_raw)
        self.coordinate_seal = encoded(self.coordinate_qualification)
        q = self.coordinate_qualification
        if (q.get("schema") != "natural-native-canonical-pcm-actual-qualified-v1"
                or q.get("status") != "qualified_actual_two_full_decoded_pcm_coordinate_identities_only"
                or q.get("beat_phase_qualified") is not False
                or q.get("musical_entry_qualified") is not False
                or q.get("production_activation") is not False
                or len(q.get("tracks",[])) != 2):
            raise ValueError("Exact two-source decoded-coordinate qualification required.")
        self.coordinate_mappings = []
        for index,(track,source_entry) in enumerate(zip(q["tracks"],p["source_entries"])):
            entry = source_entry.get("prepared_entry")
            if entry is None or track.get("source_index") != index or any(track["source_reference"][k] != entry["original_source"][k] for k in ("path","sha256")):
                raise ValueError("Coordinate proof belongs to other saved originals.")
            mapping = track.get("mapping",{})
            if (mapping.get("status") != "exact_decoded_pcm_coordinate_identity"
                    or mapping.get("native_origin_frame") != 0
                    or mapping.get("native_frames_per_canonical_frame") != [1,1]
                    or mapping.get("complete_original_recording_compared") is not True
                    or mapping.get("phase_offset_fitted") is not False
                    or track.get("full_decoded_pcm_equal") is not True
                    or type(track.get("native_frame_count")) is not int
                    or track["native_frame_count"] <= 0
                    or track["native_frame_count"] != track["canonical_frame_count"]
                    or track["native_pcm_sha256"] != track["canonical_pcm_sha256"]
                    or track.get("different_float32_sample_values") != 0
                    or track.get("sample_rate_hz") != RATE or track.get("channels") != 2):
                raise ValueError("Whole original decoded-coordinate identity is incomplete.")
            boundaries = track.get("saved_entry_boundaries",[])
            expected = entry["geometry"]["canonical_boundary_frames"]
            if (len(boundaries) != 9 or len(expected) != 9
                    or [v["canonical_frame"] for v in boundaries] != expected
                    or any(v["native_decoded_frame"] != v["canonical_frame"]
                           or v["sample_coordinate_offset"] != 0
                           or v["status"] != "exact_same_index_pcm_mapping" for v in boundaries)):
                raise ValueError("Saved observed entry boundaries differ from exact coordinate proof.")
            self.coordinate_mappings.append({"source_reference":deepcopy(track["source_reference"]),
                "canonical_reference":deepcopy(track["canonical_reference"]),
                "mapping":deepcopy(mapping),"complete_frame_count":track["native_frame_count"],
                "saved_entry_boundaries":deepcopy(boundaries),
                "musical_beat_phase_qualified":False,"container_timestamps_qualified":False})
        self.coordinate_mapping_seal = encoded(self.coordinate_mappings)
        self.verify()

    def retain(self,row):
        path=Path(row["path"]);proof=self.identity(path)
        if (proof[0][4],proof[2]) != (row["bytes"],row["sha256"]):
            raise ValueError("Original linked leaf differs.")
        if path in self.proofs and proof != self.proofs[path]:
            raise ValueError("Original linked owner changed; no recapture.")
        self.proofs[path]=proof

    def verify(self):
        c=self.context
        if self.tempo_module._ramp is not self.ramp:
            raise ValueError("Original union clock kernel changed.")
        if self.context_identity != (c.started,c.deadline,c.clock,c._supervisor_guard,
                                      c.memory_mib,c.available_floor_mib):
            raise ValueError("Original observer context changed.")
        if encoded(self.preparation) != self.preparation_seal:
            raise ValueError("Original preparation semantics changed.")
        if (encoded(self.coordinate_qualification) != self.coordinate_seal
                or encoded(self.coordinate_mappings) != self.coordinate_mapping_seal):
            raise ValueError("Original decoded-coordinate qualification semantics changed.")
        for path,proof in self.proofs.items():
            if self.identity(path) != proof:
                raise ValueError("Original preparation/execution dependency changed.")

    def _edges(self):
        entries=[r.get("prepared_entry") for r in self.preparation["source_entries"]]
        if any(e is None for e in entries):
            return [],["one source has no complete pulse-aligned eight observed cycles"]
        for e in entries:
            if (e["sample_rate_hz"] != RATE or e["prepared_observed_cycle_count"] != 8
                    or e["component_layout"] != ["drums_left","drums_right","bass_left","bass_right","other_left","other_right"]
                    or e["render_authorized"] is not False or e["musical_entry_qualified"] is not False):
                raise ValueError("Natural component geometry or eligibility changed.")
        boundaries=[e["geometry"]["canonical_boundary_frames"] for e in entries]
        if any(len(b)!=9 or any(type(x) is not int for x in b)
                or any(a>=z for a,z in zip(b,b[1:])) for b in boundaries):
            raise ValueError("Exactly nine increasing observed cycle boundaries are required.")
        previews=[];conflicts=[]
        for cycles in range(4,9):
            source=[b[:cycles+1] for b in boundaries]
            lengths=[b[-1]-b[0] for b in source]
            common_length=Fraction(sum(lengths),2)
            ratios=[Fraction(n)/common_length for n in lengths]
            if any(not Fraction(4,5)<=ratio<=Fraction(5,4) for ratio in ratios):
                conflicts.append({"observed_cycles":cycles,"reason":"quantized source-to-output ratio exceeds original4/5..5/4 backend domain"})
                continue
            # Genuine existing interval-ramp kernel. Units here are observed
            # cycles, explicitly not certified quarter-note beats or bars.
            outputs=[self.ramp(b,ratio,ratio,output_start=0)
                     for b,ratio in zip(source,ratios)]
            phase=[a-b for a,b in zip(outputs[0],outputs[1])]
            previews.append({"mixing_observed_cycles":cycles,"physical_bar_count":None,
                "source_canonical_boundaries":source,"prepared_asset_references":[deepcopy(e["asset_reference"]) for e in entries],
                "conditional_local_output_boundaries":outputs,
                "cross_source_cycle_phase_error_frames":phase,
                "shared_exact_cycle_grid":not any(phase),"source_to_output_ratios":[[r.numerator,r.denominator] for r in ratios],
                "complete_customer_target_allocated":False,"render_authorized":False,
                "bass_control_execution":"not executed; genuine retained union render_set remains the only rendering delegate",
                "backend_transform_execution":"not executed; intended keyframes are not waveform evidence"})
        return previews,conflicts

    def __call__(self,request,reports,folder):
        original=encoded([request,reports]);inputs=self.preparation["candidate_selection_inputs"]
        if len(request.get("tracks",[])) != 2 or len(reports) != 2:
            raise ValueError("This saved natural diagnostic is bounded to the two original sources.")
        ids=[r["source_sha256"] for r in request["tracks"]]
        if ids != inputs["source_sha256"] or ids != [r["source"]["sha256"] for r in reports]:
            raise ValueError("Saved observation belongs to other requested originals.")
        expected_sources = [row["source_reference"] for row in self.coordinate_mappings]
        if any((track["source_path"],track["source_bytes"],track["source_sha256"]) !=
               (source["path"],source["bytes"],source["sha256"])
               for track,source in zip(request["tracks"],expected_sources)):
            raise ValueError("Requested original byte references differ from earned coordinate proof.")
        reports_match=[hashlib.sha256(encoded(r)).hexdigest() for r in reports] == inputs["report_semantic_sha256"]
        previews,conflicts=self._edges()
        result={"schema":"prepared-entry-policy-observation-v1","status":"unsupported",
            "reason":"Natural conditional assets are prepared; independent musical and vocal authority is insufficient.",
            "purpose":"natural_saved_observation_diagnostic_only","refuse_playable_output":True,
            "request_target_frames":request["target_frames"],"all_uploaded_tracks_required":True,
            "source_sha256":ids,"preparation_reference":deepcopy(self.preparation_reference),
            "saved_baseline_reports_equal_supplied_reports":reports_match,
            "decoded_coordinate_qualification_reference":deepcopy(self.coordinate_reference),
            "earned_decoded_coordinate_mappings":deepcopy(self.coordinate_mappings),
            "coordinate_scope":"Original first decoded PCM frame only for these two exact assets; not packet timestamps or musical beat truth.",
            "conditional_edge_previews":previews,"geometry_conflicts":conflicts,
            "candidate_selection_inputs":deepcopy(inputs),
            "execution_module_references":deepcopy(self.implementations),
            "remaining_independent_requirements":list(BLOCKERS),
            "controller_renderer_invoked":False,"render_count":0,"new_worker_calls":0,
            "selected_candidate":None,"accepted_instrumental_entry_policy":False,
            "natural_acceptance":False,"production_activation":False}
        if not reports_match:result["remaining_independent_requirements"].append("saved baseline reports differ from current full analysis; never substitute old combined closure")
        self.context.guard()
        native=time.monotonic()
        sampled=self.context.clock()
        if not math.isfinite(sampled) or sampled>=self.context.deadline-90:
            raise TimeoutError("Original analysis allowance exhausted before natural observer return.")
        self.verify()
        if encoded([request,reports]) != original:
            raise ValueError("Original caller request/reports changed at observer callback.")
        if sampled+(time.monotonic()-native)>=self.context.deadline-90:
            raise TimeoutError("Original analysis allowance exhausted during final observer proof.")
        return deepcopy(result)
