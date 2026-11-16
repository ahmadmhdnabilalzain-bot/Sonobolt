#!/usr/bin/env python3
"""Pod side of the audio-language-model ear test (docs/hear/ALM-TEST.md, DJAI-310): asks every blind clip the fixed
questions of questions.json and writes the answers as text. No audio is written to OUT.

    python tools/alm_ear/ask.py --in IN_DIR --out OUT_DIR [--deadline EPOCH] [--tiny]

IN_DIR holds alm-ear-clips-v1.tar (the private release asset) or an unpacked clips/ folder; every clip is checked
against the SHA-256 in manifest.json before anything is asked. Models are tried in the order of questions.json:
the first is dropped for the next (pre-registered rule) if it fails to load or run, or if its first batch shows that
phases 1-3 cannot finish before the deadline. --tiny (the CPU rehearsal) builds each model's architecture at toy size
with random weights from its real config and processor files: it tests the code path, not the answers.

Outputs: answers.jsonl (one line per answer: model, phase, question, clip or pair and order, seed, text, seconds),
status.json (which model answered what, versions, GPU, why anything stopped).
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import shutil
import sys
import tarfile
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARGIN_S = 240


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verify_inputs(in_dir: Path, work: Path, manifest: dict) -> dict[str, Path]:
    """clip id -> FLAC path, after the SHA-256 checks. Refuses any mismatch or a missing clip."""
    tar = in_dir / manifest["tar"]
    root = in_dir
    if tar.exists():
        if sha256(tar) != manifest["tar_sha256"]:
            raise SystemExit(f"{tar.name}: SHA-256 differs from manifest.json")
        work.mkdir(parents=True, exist_ok=True)
        with tarfile.open(tar) as t:
            for m in t.getmembers():
                if not (m.isfile() and m.name.startswith("clips/") and m.name.endswith(".flac") and ".." not in m.name):
                    raise SystemExit(f"{tar.name}: unexpected member {m.name}")
            t.extractall(work, filter="data")
        root = work
    out = {}
    for c in manifest["clips"]:
        p = root / c["file"]
        if not p.exists() or sha256(p) != c["sha256"]:
            raise SystemExit(f"{c['id']}: missing or SHA-256 differs")
        out[c["id"]] = p
    return out


def load_audio(p: Path, sr: int):
    import numpy as np
    import soundfile as sf
    x, s = sf.read(str(p), dtype="float32", always_2d=False)
    if s != sr or getattr(x, "ndim", 1) != 1:
        raise SystemExit(f"{p.name}: {s} Hz, ndim {x.ndim}; expected {sr} Hz mono")
    return np.ascontiguousarray(x)


def work_items(q: dict, clip_ids: list[str], pairs: list[dict]) -> list[dict]:
    """Every answer to ask, in the pre-registered phase order."""
    cq = {x["id"]: x for x in q["clip_questions"]}
    items = [{"phase": 1, "q": "score", "clips": [c], "seed": None} for c in clip_ids]
    for p in pairs:
        items.append({"phase": 2, "q": "pair", "pair": p["id"], "order": "ab", "clips": [p["a"], p["b"]], "seed": None})
        items.append({"phase": 2, "q": "pair", "pair": p["id"], "order": "ba", "clips": [p["b"], p["a"]], "seed": None})
    for qid in ("repeat", "pitch", "scratch", "release"):
        items += [{"phase": 3, "q": qid, "clips": [c], "seed": None} for c in clip_ids]
    items += [{"phase": 4, "q": "describe", "clips": [c], "seed": None} for c in clip_ids]
    cs = q["decoding"]["consistency_samples"]
    for s in cs["seeds"]:
        items += [{"phase": 5, "q": cs["question"], "clips": [c], "seed": s} for c in clip_ids]
    for it in items:
        it["max_new_tokens"] = (q["pair_question"] if it["q"] == "pair" else cq[it["q"]])["max_new_tokens"]
    return items


def messages(q: dict, it: dict, paths: dict[str, Path]) -> list[dict]:
    if it["q"] == "pair":
        pq = q["pair_question"]
        a, b = it["clips"]
        content = [{"type": "text", "text": pq["before_a"]}, {"type": "audio", "audio": str(paths[a])},
                   {"type": "text", "text": pq["before_b"]}, {"type": "audio", "audio": str(paths[b])},
                   {"type": "text", "text": pq["text"]}]
    else:
        text = next(x["text"] for x in q["clip_questions"] if x["id"] == it["q"])
        content = [{"type": "audio", "audio": str(paths[it["clips"][0]])}, {"type": "text", "text": text}]
    return [{"role": "system", "content": [{"type": "text", "text": q["system"]}]}, {"role": "user", "content": content}]


def batches(items: list[dict], q: dict):
    """Consecutive items of the same phase, question and seed, at most the configured batch size."""
    cur = []
    for it in items:
        size = q["pair_batch_size"] if it["q"] == "pair" else q["batch_size"]
        if cur and ((cur[0]["phase"], cur[0]["q"], cur[0]["seed"]) != (it["phase"], it["q"], it["seed"]) or len(cur) >= size):
            yield cur
            cur = []
        cur.append(it)
    if cur:
        yield cur


# ------------------------------------------------------------------ models
def classes(family: str):
    import transformers as T
    if family == "qwen3_omni":
        return T.Qwen3OmniMoeForConditionalGeneration, T.Qwen3OmniMoeProcessor, T.Qwen3OmniMoeConfig
    return T.Qwen2_5OmniForConditionalGeneration, T.Qwen2_5OmniProcessor, T.Qwen2_5OmniConfig


SMALL_FILES = ["*.json", "*.txt", "tokenizer*", "vocab.json", "merges.txt"]


def fetch(spec: dict, cache: Path, tiny: bool) -> Path:
    from huggingface_hub import snapshot_download
    pats = SMALL_FILES if tiny else SMALL_FILES + ["*.safetensors"]
    return Path(snapshot_download(spec["id"], revision=spec["revision"], allow_patterns=pats,
                                  local_dir=cache / spec["id"].replace("/", "--")))


def shrink(cfg: dict, family: str) -> dict:
    """The model's own config at toy size (rehearsal only): same classes, same token ids, random weights."""
    th = cfg["thinker_config"]
    tc = th["text_config"]
    tc.update(hidden_size=64, intermediate_size=128, num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2,
              head_dim=16, max_window_layers=2)
    if "rope_scaling" in tc and tc["rope_scaling"] and "mrope_section" in tc["rope_scaling"]:
        tc["rope_scaling"]["mrope_section"] = [2, 3, 3]
    if family == "qwen3_omni":
        tc.update(moe_intermediate_size=32, num_experts=4, num_experts_per_tok=2, decoder_sparse_step=1, mlp_only_layers=[])
    ac = th["audio_config"]
    ac.update(d_model=64, encoder_layers=1, encoder_attention_heads=4, encoder_ffn_dim=128, output_dim=64)
    if "downsample_hidden_size" in ac:
        ac["downsample_hidden_size"] = 32
    vc = th["vision_config"]
    for k, v in {"depth": 1, "hidden_size": 32, "embed_dim": 32, "num_heads": 2, "intermediate_size": 64,
                 "out_hidden_size": 64, "fullatt_block_indexes": [0], "deepstack_visual_indexes": []}.items():
        if k in vc:
            vc[k] = v
    cfg["enable_audio_output"] = False
    return cfg


def load_model(spec: dict, path: Path, tiny: bool):
    import torch
    Model, Proc, Config = classes(spec["family"])
    proc = Proc.from_pretrained(str(path))
    proc.tokenizer.padding_side = "left"
    if tiny:
        cfg = Config.from_dict(shrink(json.loads((path / "config.json").read_text()), spec["family"]))
        torch.manual_seed(0)
        model = Model(cfg).to(torch.float32).eval()
        return model, proc
    cfg = Config.from_pretrained(str(path))
    cfg.enable_audio_output = False                      # the talker (speech output) is never built
    kw = {"config": cfg, "dtype": torch.bfloat16, "device_map": "cuda:0", "attn_implementation": "sdpa"}
    if spec["family"] == "qwen3_omni":
        from transformers import BitsAndBytesConfig
        kw["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16,
            llm_int8_skip_modules=["audio_tower", "visual", "lm_head", "gate"])   # "gate" = the MoE routers only
    model = Model.from_pretrained(str(path), **kw).eval()
    return model, proc


def generate(model, proc, q: dict, batch: list[dict], paths: dict[str, Path], audio: dict, tiny: bool) -> list[str]:
    import torch
    convs = [messages(q, it, paths) for it in batch]
    texts = [proc.apply_chat_template(c, add_generation_prompt=True, tokenize=False) for c in convs]
    auds = [audio[c] for it in batch for c in it["clips"]]
    inputs = proc(text=texts, audio=auds, return_tensors="pt", padding=True)
    audio_id = proc.tokenizer.convert_tokens_to_ids("<|AUDIO|>" if "<|AUDIO|>" in proc.tokenizer.get_vocab() else "<|audio_pad|>")
    if "input_features" not in inputs or not bool((inputs["input_ids"] == audio_id).any()):
        raise RuntimeError("no audio features or audio tokens in the prompt: the audio did not reach the model")
    dev = next(model.thinker.parameters()).device
    inputs = {k: (v.to(dev) if hasattr(v, "to") else v) for k, v in inputs.items()}
    if "input_features" in inputs and not tiny:
        inputs["input_features"] = inputs["input_features"].to(torch.bfloat16)
    it = batch[0]
    gen = {"max_new_tokens": 4 if tiny else it["max_new_tokens"], "do_sample": it["seed"] is not None}
    if it["seed"] is not None:
        cs = q["decoding"]["consistency_samples"]
        gen.update(temperature=cs["temperature"], top_p=cs["top_p"])
        torch.manual_seed(it["seed"])
    tok = proc.tokenizer
    with torch.inference_mode():
        out = model.thinker.generate(**inputs, **gen, pad_token_id=tok.pad_token_id or tok.eos_token_id)
    seqs = out.sequences if hasattr(out, "sequences") else out
    new = seqs[:, inputs["input_ids"].shape[1]:]
    return [t.strip() for t in tok.batch_decode(new, skip_special_tokens=True)]


def versions() -> dict:
    v = {"python": sys.version.split()[0]}
    for m in ("torch", "transformers", "accelerate", "bitsandbytes", "huggingface_hub", "numpy", "soundfile"):
        try:
            v[m] = __import__(m).__version__
        except Exception:          # noqa: BLE001
            v[m] = None
    return v


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="in_dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", default="/root/alm-work")
    ap.add_argument("--deadline", type=float, default=time.time() + 3 * 3600)
    ap.add_argument("--tiny", action="store_true", help="rehearsal: toy-size random models, 4 tokens per answer")
    ap.add_argument("--limit", type=int, default=0, help="rehearsal: only the first N clips and N pairs")
    ap.add_argument("--from-model", type=int, default=0, help="rehearsal: start at this model of questions.json")
    a = ap.parse_args(argv)
    t0 = time.time()
    out, work = Path(a.out), Path(a.work)
    out.mkdir(parents=True, exist_ok=True)
    q = json.loads((HERE / "questions.json").read_text())
    manifest = json.loads((HERE / "manifest.json").read_text())
    pairs = json.loads((HERE / "pairs.json").read_text())["pairs"]
    status = {"tiny": a.tiny, "versions": versions(), "models": [], "model_answered": None, "phases": {}, "ok": False}

    def save():
        status["seconds"] = round(time.time() - t0)
        (out / "status.json").write_text(json.dumps(status, indent=1))

    paths = verify_inputs(Path(a.in_dir), work / "in", manifest)
    clip_ids = [c["id"] for c in manifest["clips"]]
    if a.limit:
        clip_ids, pairs = clip_ids[:a.limit], [p for p in pairs if p["a"] in clip_ids[:a.limit] and p["b"] in clip_ids[:a.limit]] or [
            {"id": "pair_rehearsal", "a": clip_ids[0], "b": clip_ids[1]}]
    status["inputs"] = {"clips": len(clip_ids), "pairs": len(pairs), "verified_sha256": True}
    audio = {c: load_audio(paths[c], manifest["sr"]) for c in clip_ids}
    items = work_items(q, clip_ids, pairs)
    weight = sum(x["max_new_tokens"] for x in items if x["phase"] <= 3)       # token budget of phases 1-3
    try:
        import torch
        if torch.cuda.is_available():
            status["gpu"] = {"name": torch.cuda.get_device_name(0),
                             "total_gb": round(torch.cuda.get_device_properties(0).total_memory / 2**30, 1)}
    except Exception:          # noqa: BLE001
        pass
    save()
    answers = open(out / "answers.jsonl", "a", encoding="utf-8")
    specs = q["models"][a.from_model:]
    for n, spec in enumerate(specs):
        rec = {"id": spec["id"], "revision": spec["revision"], "load": "toy-size random weights (rehearsal)" if a.tiny else spec["load"]}
        status["models"].append(rec)
        last = n == len(specs) - 1
        model = None
        try:
            ts = time.time()
            path = fetch(spec, work / "hf", a.tiny)
            rec["download_s"] = round(time.time() - ts)
            ts = time.time()
            model, proc = load_model(spec, path, a.tiny)
            rec["load_s"] = round(time.time() - ts)
            if not a.tiny:
                rec["gpu_gb_after_load"] = round(torch.cuda.memory_allocated() / 2**30, 2)
            save()
            done_tokens, gen_s, stopped = 0, 0.0, None
            for b in batches(items, q):
                left = a.deadline - time.time()
                if gen_s and left < MARGIN_S + 1.5 * gen_s / max(1, done_tokens) * sum(x["max_new_tokens"] for x in b):
                    stopped = f"deadline: {round(left)} s left before phase {b[0]['phase']} {b[0]['q']}"
                    break
                ts = time.time()
                texts = generate(model, proc, q, b, paths, audio, a.tiny)
                dt = time.time() - ts
                gen_s += dt
                done_tokens += sum(x["max_new_tokens"] for x in b)
                for it, text in zip(b, texts):
                    row = {"model": spec["id"], "phase": it["phase"], "q": it["q"], "seed": it["seed"], "text": text,
                           "batch_s": round(dt, 2)}
                    row.update({"pair": it["pair"], "order": it["order"], "clips": it["clips"]} if it["q"] == "pair" else {"clip": it["clips"][0]})
                    answers.write(json.dumps(row, ensure_ascii=False) + "\n")
                answers.flush()
                ph = status["phases"].setdefault(spec["id"], {})
                ph[str(b[0]["phase"])] = ph.get(str(b[0]["phase"]), 0) + len(b)
                if done_tokens == sum(x["max_new_tokens"] for x in b) and not a.tiny and not last:
                    # pre-registered: drop this model if phases 1-3 cannot finish in the time left (x1.25 margin)
                    need = gen_s / done_tokens * (weight - done_tokens) * 1.25
                    rec["first_batch_s"], rec["projected_phases_1_3_s"] = round(dt, 1), round(need)
                    if need > a.deadline - time.time() - MARGIN_S - 20 * 60:     # 20 min kept for the fallback model
                        stopped = f"too slow: phases 1-3 need about {round(need)} s, {round(a.deadline - time.time())} s left"
                        break
                save()
            rec["stopped"] = stopped
            rec["generation_s"] = round(gen_s)
            done13 = sum(v for k, v in status["phases"].get(spec["id"], {}).items() if int(k) <= 3)
            need13 = sum(1 for x in items if x["phase"] <= 3)
            rec["phases_1_3_complete"] = done13 == need13
            if rec["phases_1_3_complete"]:
                status["model_answered"] = spec["id"]
                status["ok"] = True
                save()
                break
            if stopped and stopped.startswith("deadline"):
                break                       # no time for another model either
        except Exception as e:          # noqa: BLE001 - recorded; the next model is tried
            rec["error"] = f"{type(e).__name__}: {str(e)[:500]}"
            rec["traceback_tail"] = traceback.format_exc()[-1500:]
        finally:
            save()
            del model
            gc.collect()
            try:
                torch.cuda.empty_cache()
            except Exception:          # noqa: BLE001
                pass
            if not a.tiny:
                shutil.rmtree(work / "hf" / spec["id"].replace("/", "--"), ignore_errors=True)   # disk for the next one
    answers.close()
    save()
    print(json.dumps({k: status[k] for k in ("model_answered", "phases", "ok")}, indent=1))
    return 0 if status["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
