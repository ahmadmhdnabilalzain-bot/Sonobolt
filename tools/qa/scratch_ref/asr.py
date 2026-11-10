import sys, json, os
import numpy as np, soundfile as sf, librosa
import sherpa_onnx
D = sys.argv[1]; M = sys.argv[2]
rec = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=f"{M}/base.en-encoder.int8.onnx", decoder=f"{M}/base.en-decoder.int8.onnx",
                                                 tokens=f"{M}/base.en-tokens.txt", language="en", task="transcribe", num_threads=2)
files = json.load(open(sys.argv[3]))
out = {}
for f in files:
    x, sr = sf.read(os.path.join(D, f), always_2d=True)
    y = librosa.resample(x.mean(1), orig_sr=sr, target_sr=16000).astype(np.float32)
    pad = np.zeros(int(0.5 * 16000), np.float32)
    y = np.concatenate([pad, y, pad])
    s = rec.create_stream(); s.accept_waveform(16000, y); rec.decode_stream(s)
    out[f] = s.result.text.strip()
    print(f, "|", out[f], flush=True)
json.dump(out, open(sys.argv[4], "w"), indent=0)
