"""DecisionLevelMax eval operations using verified stored Fourier/mel filters."""
import torch
import torch.nn.functional as f
from djai.tag_model_cnn14 import conv_block, validate_state


def strict_state(state):
    if type(state) not in (dict,__import__('collections').OrderedDict):
        raise ValueError('Expected tensor state dictionary.')
    expected=validate_state(state)
    counters={'bn0.num_batches_tracked',*[f'conv_block{i}.bn{j}.num_batches_tracked' for i in range(1,7) for j in (1,2)]}
    if not set(expected)<=set(state)<=set(expected)|counters:
        raise ValueError('Unexpected checkpoint tensor namespace.')
    for name,value in state.items():
        if not isinstance(value,torch.Tensor) or value.device.type!='cpu':raise ValueError('Non-CPU tensor state.')
        if name in counters:
            if value.shape!=torch.Size([]) or value.dtype!=torch.int64:raise ValueError('Invalid batch counter.')
        elif value.dtype!=torch.float32 or not torch.isfinite(value).all():
            raise ValueError('Nonfinite/non-float32 model tensor.')


def forward(state,waveform):
    x=torch.as_tensor(waveform,dtype=torch.float32)
    if x.shape!=(320000,) or not torch.isfinite(x).all():raise ValueError('Exactly one finite ten-second mono view required.')
    with torch.inference_mode():
        x=f.pad(x.reshape(1,1,-1),(512,512),mode='reflect')
        real=f.conv1d(x,state['spectrogram_extractor.stft.conv_real.weight'],stride=320)
        imag=f.conv1d(x,state['spectrogram_extractor.stft.conv_imag.weight'],stride=320)
        power=(real.square()+imag.square()).transpose(1,2).unsqueeze(1)
        x=10*torch.log10(torch.clamp(power@state['logmel_extractor.melW'],min=1e-10))
        frames=x.shape[2]
        x=x.transpose(1,3)
        x=f.batch_norm(x,state['bn0.running_mean'],state['bn0.running_var'],state['bn0.weight'],state['bn0.bias'],training=False,eps=1e-5).transpose(1,3)
        for i in range(1,7):x=conv_block(x,state,f'conv_block{i}',2 if i<6 else 1)
        x=x.mean(dim=3)
        x=f.max_pool1d(x,3,stride=1,padding=1)+f.avg_pool1d(x,3,stride=1,padding=1)
        x=f.relu(f.linear(x.transpose(1,2),state['fc1.weight'],state['fc1.bias']))
        coarse=torch.sigmoid(f.linear(x,state['fc_audioset.weight'],state['fc_audioset.bias']))
        repeated=coarse.repeat_interleave(32,dim=1)
        padded=torch.cat((repeated,repeated[:,-1:,:].repeat(1,frames-repeated.shape[1],1)),dim=1)
        clip=coarse.amax(dim=1)
    assert frames==1001 and coarse.shape==(1,31,527) and padded.shape==(1,1001,527)
    assert torch.isfinite(padded).all() and torch.isfinite(clip).all()
    return {'segmentwise':coarse[0].numpy(),'framewise':padded[0].numpy(),'clipwise':clip[0].numpy(),
            'geometry':{'spectrogram_frames':frames,'coarse_frames':31,'repeat_ratio':32,
                        'repeated_frames':992,'tail_padding_frames':9,'coarse_step_seconds':.32,
                        'reported_frame_step_seconds':.01,'reported_rows_are_not_10ms_onset_accuracy':True}}
