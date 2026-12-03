// "Which section is playing" on every frame, without scanning the list: the last hit first, then a binary search.

/** sections: [{start, end, ...}] ordered, non-overlapping, start <= end. An unordered list still works, by a linear scan. */
export function createSectionLookup(sections) {
  const list = Array.isArray(sections) ? sections : [];
  const ordered = list.every((s, i) => s.start <= s.end && (i === 0 || list[i - 1].end <= s.start) && !Number.isNaN(s.start) && !Number.isNaN(s.end));
  let last = -1;
  const stats = { cacheHits: 0, searches: 0, scans: 0 };
  const inside = (s, t) => t >= s.start && t < s.end;
  function atTime(t) {
    if (!Number.isFinite(t)) return null;
    if (!ordered) { stats.scans++; return list.find((s) => inside(s, t)) || null; }
    if (last >= 0 && inside(list[last], t)) { stats.cacheHits++; return list[last]; }
    if (last >= 0 && last + 1 < list.length && inside(list[last + 1], t)) { stats.cacheHits++; last++; return list[last]; }          // forward playback: the next one
    stats.searches++;
    let lo = 0, hi = list.length - 1;
    while (lo <= hi) {
      const m = (lo + hi) >> 1, s = list[m];
      if (t < s.start) hi = m - 1; else if (t >= s.end) lo = m + 1; else { last = m; return s; }
    }
    return null;
  }
  return { atTime, stats, ordered };
}
