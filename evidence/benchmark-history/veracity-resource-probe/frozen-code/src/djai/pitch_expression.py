"""Periodic pitch-modulation candidates; never asserted performer intent."""
import math
import numpy as np
from scipy.optimize import minimize_scalar

POLICY={'window_seconds':2.,'step_seconds':1.,'minimum_rate_hz':3.,'maximum_rate_hz':12.,
        'minimum_band_energy_fraction':.6,'minimum_extent_cents':20.,
        'maximum_adjacent_jump_cents':120.,'maximum_gap_seconds':.015,
        'band_edge_policy':'Nearest FFT bin included; fitted rate constrained to physical band.',
        'time_comparison_tolerance_seconds':1e-9,'jump_comparison_tolerance_cents':1e-7}


def describe_pitch_modulation(frames):
    runs=[];current=[];previous=-1.
    for row in frames:
        time=row['time_seconds'];value=row['frequency_hz']
        if not math.isfinite(time) or time<0 or time<=previous:
            raise ValueError('Pitch expression needs ordered finite timestamps.')
        previous=time
        if value is None:
            if current:runs.append(current);current=[]
            continue
        if not math.isfinite(value) or value<=0:
            raise ValueError('Pitch expression needs positive finite frequencies.')
        cents=1200*math.log2(value)
        if current and (time-current[-1][0]>POLICY['maximum_gap_seconds']+1e-9 or
                        abs(cents-current[-1][1])>POLICY['maximum_adjacent_jump_cents']+1e-7):
            runs.append(current);current=[]
        current.append((time,cents))
    if current:runs.append(current)
    events=[];eligible=0
    for run in runs:
        values=np.asarray(run,dtype=float)
        if len(values)<2:continue
        spacing=float(np.median(np.diff(values[:,0])))
        if spacing<=0 or np.max(np.abs(np.diff(values[:,0])-spacing))>1e-5:
            continue
        count=round(POLICY['window_seconds']/spacing)
        stride=max(1,round(POLICY['step_seconds']/spacing))
        if count<32:continue
        for start in range(0,len(values)-count+1,stride):
            clip=values[start:start+count];eligible+=1
            t=clip[:,0]-clip[0,0];pitch=clip[:,1]
            trend=np.column_stack((np.ones(count),t))
            residual=pitch-trend@np.linalg.lstsq(trend,pitch,rcond=None)[0]
            tapered=residual*np.hanning(count)
            power=np.abs(np.fft.rfft(tapered))**2
            power[1:-1 if count%2==0 else None]*=2
            rates=np.fft.rfftfreq(count,spacing)
            resolution=1/(count*spacing)
            # Include the nearest bin at each physical band edge; refined rates remain bounded.
            band=(rates>=POLICY['minimum_rate_hz']-resolution/2-1e-9)&(rates<=POLICY['maximum_rate_hz']+resolution/2+1e-9)
            total=float(power[1:].sum())
            fraction=float(power[band].sum()/total) if total>1e-12 else 0.
            if fraction<POLICY['minimum_band_energy_fraction']:continue
            indices=np.flatnonzero(band)
            peak=int(indices[np.argmax(power[band])]);rate=float(rates[peak])
            resolution=1/(count*spacing)
            lower=max(POLICY['minimum_rate_hz'],rate-resolution/2)
            upper=min(POLICY['maximum_rate_hz'],rate+resolution/2)
            def fitted(frequency):
                basis=np.column_stack((np.sin(2*np.pi*frequency*t),np.cos(2*np.pi*frequency*t),np.ones(count),t))
                coefficients=np.linalg.lstsq(basis,pitch,rcond=None)[0]
                error=pitch-basis@coefficients
                return float(error@error),coefficients
            optimum=minimize_scalar(lambda frequency:fitted(frequency)[0],bounds=(lower,upper),
                method='bounded',options={'xatol':1e-5,'maxiter':50})
            rate=min([lower,upper,float(optimum.x)],key=lambda frequency:fitted(frequency)[0])
            _,coefficients=fitted(rate)
            extent=2*float(np.hypot(coefficients[0],coefficients[1]))
            if extent<POLICY['minimum_extent_cents']:continue
            events.append({'start_seconds':float(clip[0,0]),'end_seconds':float(clip[-1,0]),
                'rate_hz':rate,'sinusoidal_peak_to_peak_cents':extent,
                'band_spectral_energy_fraction':fraction,'rate_resolution_hz':1/(count*spacing)})
    return {'status':'estimated' if eligible else 'unavailable','events':events,
        'eligible_windows':eligible,'configuration':dict(POLICY),
        'score_kind':'uncalibrated_heuristic',
        'method':'Two-second uniform pitch windows; linear detrending, one-sided Hann spectral energy, bounded local frequency refinement and sinusoidal fit.',
        'limitations':['Periodic pitch changes are candidates, not proof of intentional vibrato or ornamentation.',
            'Tracking errors, interacting pitches and separation artifacts can create modulation.',
            'Only continuous valid pitch within the declared rate/extent/jump guards is considered.',
            'Adjacent windows overlap; event rows are observations, not distinct performed ornaments.',
            'Band spectral energy fraction is windowed signal concentration, not correctness probability.']}
