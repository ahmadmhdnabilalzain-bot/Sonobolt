"""Bounded evaluation adapter for CPJKU/veracity pinned0983900f.

Adapted from svd/core/model.py. No checkpoint deserialization or audio decoding.
Full upstream MIT notice follows; inference parity does not establish accuracy.
"""
# MIT License
# 
# Copyright (c) 2021 Institute of Computational Perception
# 
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# 
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# 
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

RATE=22050
HOP=315
FFT=1024
CONTEXT=115
MAX_SAMPLES=RATE*30
MAX_OUTPUT_FRAMES=2101

def create_mel_filterbank(sample_rate, frame_len, num_bands, min_freq, max_freq):
    """
    Taken from https://github.com/f0k/ismir2015/blob/master/experiments/audio.py:
    Creates a mel filterbank of `num_bands` triangular filters, with the first
    filter starting at `min_freq` and the last one stopping at `max_freq`.
    Returns the filterbank as a matrix suitable for a dot product against
    magnitude spectra created from samples at a sample rate of `sample_rate`
    with a window length of `frame_len` samples.
    """
    # prepare output matrix
    input_bins = (frame_len // 2) + 1
    filterbank = np.zeros((input_bins, num_bands))

    # mel-spaced peak frequencies
    min_mel = 1127 * np.log1p(min_freq / 700.0)
    max_mel = 1127 * np.log1p(max_freq / 700.0)
    spacing = (max_mel - min_mel) / (num_bands + 1)
    peaks_mel = min_mel + np.arange(num_bands + 2) * spacing
    peaks_hz = 700 * (np.exp(peaks_mel / 1127) - 1)
    fft_freqs = np.linspace(0, sample_rate / 2., input_bins)
    peaks_bin = np.searchsorted(fft_freqs, peaks_hz)

    # fill output matrix with triangular filters
    for b, filt in enumerate(filterbank.T):
        # The triangle starts at the previous filter's peak (peaks_freq[b]),
        # has its maximum at peaks_freq[b+1] and ends at peaks_freq[b+2].
        left_hz, top_hz, right_hz = peaks_hz[b:b+3]  # b, b+1, b+2
        left_bin, top_bin, right_bin = peaks_bin[b:b+3]
        # Create triangular filter compatible to yaafe
        filt[left_bin:top_bin] = ((fft_freqs[left_bin:top_bin] - left_hz) /
                                  (top_bin - left_bin))
        filt[top_bin:right_bin] = ((right_hz - fft_freqs[top_bin:right_bin]) /
                                   (right_bin - top_bin))
        filt[left_bin:right_bin] /= filt[left_bin:right_bin].sum()

    return torch.tensor(filterbank, dtype=torch.float)


class VeracityNetwork(nn.Module):
    """Exact ismir2015/log/mel_orig/zero-mean eval architecture."""
    def __init__(self):
        super().__init__()
        self.freq_norm=nn.BatchNorm1d(80,eps=1e-4,affine=False)
        self.conv1=nn.Conv2d(1,64,3)
        self.conv2=nn.Conv2d(64,32,3)
        self.conv3=nn.Conv2d(32,128,3,dilation=(3,1))
        self.conv4=nn.Conv2d(128,64,3,dilation=(3,1))
        self.conv_16=nn.Conv2d(64,128,(3,18),dilation=(3,1))
        for name,n in [('bn1',64),('bn2',32),('bn3',128),('bn4',64),('bn_16',128),('bn_d1',256),('bn_d2',64)]:
            setattr(self,name,nn.BatchNorm2d(n,eps=1e-4))
        self.fc1=nn.Conv2d(64,256,(11,7),dilation=(9,1))
        self.fc2=nn.Conv2d(256,64,1)
        self.fc3=nn.Conv2d(64,1,1)
        self.register_buffer('mel',create_mel_filterbank(RATE,FFT,80,27.5,8000),persistent=False)
        self.eval()

    def forward(self,x,preprocess=True):
        if self.training:raise ValueError('Adapter supports eval mode only')
        bins=513 if preprocess else 80
        if not isinstance(x,torch.Tensor) or x.device.type!='cpu' or x.dtype!=torch.float32 or x.ndim!=4 or x.shape[0]!=1 or x.shape[1]!=1 or x.shape[3]!=bins or not 115<=x.shape[2]<=MAX_OUTPUT_FRAMES+114:
            raise ValueError('Expected bounded CPU float32 [1,1,time,bins]')
        if not torch.isfinite(x).all() or preprocess and torch.any(x<0):raise ValueError('Invalid feature values')
        if preprocess:x=torch.log(torch.maximum(x@self.mel,torch.tensor(1e-7)))
        x=self.freq_norm(x.transpose(1,-1).squeeze(-1)).unsqueeze(-1).transpose(1,-1)
        weight=self.conv1.weight-self.conv1.weight.mean(dim=(2,3),keepdim=True)
        x=F.leaky_relu(self.bn1(F.conv2d(x,weight)),.01)
        x=F.leaky_relu(self.bn2(self.conv2(x)),.01)
        x=F.max_pool2d(x,3,stride=(1,3))
        x=F.leaky_relu(self.bn3(self.conv3(x)),.01)
        x=F.leaky_relu(self.bn4(self.conv4(x)),.01)
        x=F.max_pool2d(x,3,stride=(1,3),dilation=(3,1))
        x=F.leaky_relu(self.bn_d1(self.fc1(x)),.01)
        x=F.leaky_relu(self.bn_d2(self.fc2(x)),.01)
        result=self.fc3(x).reshape(-1,1)
        if not torch.isfinite(result).all():raise ValueError('Nonfinite network output')
        return result

    @torch.inference_mode()
    def probabilities(self,x):return torch.sigmoid(self(x)).flatten()

    def load_tensor_state(self,state):
        """Caller must deserialize with torch.load(weights_only=True,map_location='cpu')."""
        expected=self.state_dict()
        if not isinstance(state,dict) or set(state)!=set(expected):raise ValueError('Checkpoint key mismatch')
        for k,v in state.items():
            if not isinstance(v,torch.Tensor) or v.device.type!='cpu' or v.layout!=torch.strided or v.shape!=expected[k].shape or v.dtype!=expected[k].dtype or not torch.isfinite(v).all():raise ValueError('Invalid checkpoint tensor: '+k)
            if k.endswith('running_var') and torch.any(v<0):raise ValueError('Negative BN variance')
        self.load_state_dict(state,strict=True);self.eval()
        return self

def magnitude_spectrum(audio):
    """22.05k mono samples; centered reflect STFT, periodic Hann, magnitude."""
    if not isinstance(audio,np.ndarray) or audio.dtype!=np.float32 or audio.ndim!=1 or not 513<=len(audio)<=MAX_SAMPLES or not np.isfinite(audio).all():raise ValueError('Expected513..661500 finite float32 mono samples')
    x=torch.from_numpy(audio.copy())
    with torch.inference_mode():
        result=torch.stft(x,n_fft=FFT,hop_length=HOP,win_length=FFT,window=torch.hann_window(FFT),center=True,pad_mode='reflect',normalized=False,onesided=True,return_complex=True).abs().T
    if not torch.isfinite(result).all():raise ValueError('Nonfinite magnitude')
    return result

def padded_spectrum(audio):
    """57 ZERO magnitude-spectrum frames each edge, before mel/log."""
    spec=magnitude_spectrum(audio)
    return F.pad(spec,(0,0,57,57))[None,None]

def build_network():return VeracityNetwork()
def prepare_spectrum(waveform):return padded_spectrum(waveform)

@torch.inference_mode()
def predict_logits(model,waveform,batch_size=16):
    """Chunk output frames with their exact114-frame halo; no padding at seams."""
    if isinstance(batch_size,bool) or not isinstance(batch_size,int) or not 1<=batch_size<=32:raise ValueError('Output chunk must be1..32frames')
    spectrum=prepare_spectrum(waveform);count=spectrum.shape[2]-114;parts=[]
    for start in range(0,count,batch_size):
        end=min(count,start+batch_size)
        parts.append(model(spectrum[:,:,start:end+114,:]).flatten())
    result=torch.cat(parts).cpu().numpy()
    if len(result)!=count or not np.isfinite(result).all():raise ValueError('Output frame mismatch')
    return result

@torch.inference_mode()
def predict_scores(model,waveform,batch_size=16):
    """Sigmoid of bounded chunked logits; callers needing both can reuse logits."""
    logits=predict_logits(model,waveform,batch_size=batch_size)
    return torch.sigmoid(torch.from_numpy(logits)).numpy()
