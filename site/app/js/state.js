// The order being put together (in memory: files cannot survive a reload), the upload under way,
// and the list of this device's mixes (ids only, in localStorage).
import { MIXES_KEY, MIXES_KEPT } from "./config.js";

export const draft = {
  songs: [],        // { key, file, title, minutes }
  preset: "dj",
  minutes: 60,
  keepOrder: false,
  request: "",
  name: "",
  email: "",
  rights: false,
  age: false,
  terms: false,
  quote: null,      // the last answer from POST /api/quote
};

// The running upload: { loaded, total, startedAt, abort, error, retry }.
export const upload = { active: null };

export function resetOrder() {
  Object.assign(draft, { songs: [], keepOrder: false, request: "", rights: false, age: false, terms: false, quote: null });
}

export function requestText() {
  return [draft.request.trim(), draft.keepOrder && "keep my order"].filter(Boolean).join(". ");
}

export function loadMixes() {
  try {
    const list = JSON.parse(localStorage.getItem(MIXES_KEY));
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function saveMixes(list) {
  try {
    localStorage.setItem(MIXES_KEY, JSON.stringify(list.slice(0, MIXES_KEPT)));
  } catch {
    // private browsing: the link still works, the list just stays empty
  }
}

export function rememberMix(id, songs, length) {
  saveMixes([{ id, songs, length, at: Date.now() }, ...loadMixes().filter((m) => m.id !== id)]);
}

export function forgetMix(id) {
  saveMixes(loadMixes().filter((m) => m.id !== id));
}
