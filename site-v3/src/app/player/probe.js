// Does the audio route answer Range requests? A GET for the first two bytes: 206 = yes, 200 = the host ignored Range
// (scrubbing would refetch the whole file), anything else (error, opaque) = unknown. no-store, because a cache may answer
// a range from a stored 200 and fake "unsupported". The body is dropped at once. Never counts as a play (server side).

export async function probeRange(url, fetchFn = fetch) {
  const ctrl = typeof AbortController === 'function' ? new AbortController() : null;
  try {
    const r = await fetchFn(url, { headers: { Range: 'bytes=0-1' }, cache: 'no-store', credentials: 'same-origin', signal: ctrl ? ctrl.signal : undefined });
    if (ctrl) ctrl.abort();
    if (r.type === 'opaque') return 'unknown';
    if (r.status === 206) return 'supported';
    if (r.status === 200) return 'unsupported';
    return 'unknown';
  } catch (_) { return 'unknown'; }
}
