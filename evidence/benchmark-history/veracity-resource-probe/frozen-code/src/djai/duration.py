"""Exact integer duration allocation; section choice is deliberately separate."""


def allocate_frames(available, minimum, target_frames, overlap_frames):
    """Allocate all tracks without silently violating length/protection constraints.

    Available/minimum refer to already selected contiguous passages. Every
    interior passage must accommodate both overlaps without triple playback.
    """
    available, minimum = list(available), list(minimum)
    if not 2 <= len(available) <= 100 or len(minimum) != len(available):
        raise ValueError('Supply matching bounds for 2–100 tracks.')
    numbers = available + minimum + [target_frames, overlap_frames]
    if any(isinstance(v,bool) or not isinstance(v,int) or v <= 0 for v in numbers):
        raise ValueError('Frame counts must be positive integers.')
    required = [max(v, overlap_frames * (1 if i in (0,len(available)-1) else 2))
                for i,v in enumerate(minimum)]
    if any(low > high for low,high in zip(required,available)):
        raise ValueError('A passage cannot accommodate its protected minimum and overlaps.')
    total = target_frames + overlap_frames * (len(available)-1)
    if not sum(required) <= total <= sum(available):
        raise ValueError(f'Infeasible requested duration: supported range is {sum(required)-overlap_frames*(len(available)-1)}–{sum(available)-overlap_frames*(len(available)-1)} frames.')
    allocation = required[:]
    remaining = total-sum(allocation)
    # Equal expansion of unfixed passages, retaining exact integer remainders.
    while remaining:
        active = [i for i in range(len(available)) if allocation[i] < available[i]]
        share = max(1, remaining//len(active))
        for index in active:
            amount = min(share, available[index]-allocation[index], remaining)
            allocation[index] += amount
            remaining -= amount
    starts, cursor = [], 0
    for length in allocation:
        starts.append(cursor)
        cursor += length-overlap_frames
    return {'passage_frames': allocation, 'start_frames': starts, 'overlap_frames': overlap_frames,
            'target_frames': target_frames, 'actual_frames': cursor+overlap_frames,
            'scope': 'Exact duration allocation for supplied passages; no automatic phrase, chorus or artistic selection.'}
