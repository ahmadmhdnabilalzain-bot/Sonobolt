# WIP, unfinished (29 Dec 2026): paths point into the old session's scratch and must be changed. See ../20261229-lyrics.md.
# One listener over every test voice part: words with times to a private file; time and peak memory printed.
import sys, json, time, threading, csv
from pathlib import Path
sys.path[:0]=["/home/user/Sonobolt/src","/home/user/Sonobolt/tools/lyrics"]
import numpy as np, librosa
S=Path("/tmp/claude-0/s/915054822403/scratchpad"); O=S/"asr"
AR=["01","02","04","29","30","34","36"]; EN=["16","20","24","46"]
import align_bench as A
def jam():
    out=[]
    for r in A.songs(S/"jamendo","tune"):
        stem=Path(r["Filepath"]).stem; f=S/"stems"/f"{stem}.flac"
        if r["Language"].lower()=="english" and f.is_file(): out.append((stem,f))
    return out[:5]
def voices():
    import os
    only=os.environ.get("ONLY")
    for no in (only.split(",") if only else AR+EN):
        d=S/"own/songs"/no; sc=json.loads((d/"song.json").read_text())["scale"]
        v=(np.load(d/"vocals.npy").astype(np.float32)*sc).mean(axis=1)
        yield no, librosa.resample(v,orig_sr=44100,target_sr=16000).astype(np.float32), "ar" if no in AR else "en"
    for i,(stem,f) in enumerate([] if only else jam()):
        yield f"j{i}", librosa.load(f,sr=16000,mono=True)[0], "en"
peak=[0.0]
def watch():
    while True:
        for l in open("/proc/self/status"):
            if l.startswith("VmRSS"): peak[0]=max(peak[0],int(l.split()[1])/1e6)
        time.sleep(0.05)
def main(which):
    threading.Thread(target=watch,daemon=True).start()
    if which=="whisper":
        from djai.lean.lyrics import transcribe
        import soundfile as sf
        def run(wave,lang):
            sf.write(O/"tmp_w.wav",wave,16000)
            return [(w["word"],w["start"],w["end"]) for w in transcribe(str(O/"tmp_w.wav"),model_size="large-v3-turbo",language=lang)["words"]]
    else:
        import torch
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
        path="/root/.cache/djai/cohere-transcribe-2.0"+("-nano" if which=="nano" else "")
        proc=AutoProcessor.from_pretrained(path); model=AutoModelForSpeechSeq2Seq.from_pretrained(path,dtype=torch.bfloat16).eval()
        def run(wave,lang):
            x=proc.apply_transcription_request(wave,language=lang)
            x=x.to(model.device,dtype=model.dtype)
            index=x.get("audio_chunk_index")
            with torch.inference_mode():
                out=model.generate(**{k:v for k,v in x.items() if k!="audio_chunk_index"},return_alignment_logits=True,max_new_tokens=448)
            texts=proc.decode(out.sequences,skip_special_tokens=True)
            got=proc.align_word_timestamps(texts,out.alignment_logits,x["attention_mask"],language=lang,audio_chunk_index=index)
            return [(c["text"],c["timestamp"][0],c["timestamp"][1]) for t in got for c in t["chunks"]]
    total=0.0; audio=0.0
    for name,wave,lang in voices():
        f=O/f"{which}.{name}.json"
        if f.exists(): continue
        t=time.time(); words=run(wave,lang); dt=time.time()-t; total+=dt; audio+=len(wave)/16000
        f.write_text(json.dumps(words,ensure_ascii=False))
        print(f"{which} {name}: {len(words)} words, {dt:.0f} s for {len(wave)/16000:.0f} s, peak {peak[0]:.1f} GB",flush=True)
    print(f"{which} TOTAL {total:.0f} s for {audio:.0f} s of audio ({total/max(audio,1):.2f} x), peak {peak[0]:.1f} GB")
main(sys.argv[1])
