// One door to the engine. Screens call only these functions, and fake.js offers the same ones.
import { API_BASE, DEV_HOST } from "./config.js";

const local = DEV_HOST.test(location.hostname);
const query = new URLSearchParams(location.search);
const BASE = (local && query.get("api")) || API_BASE;

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status; // 0 means the server could not be reached, -1 that the customer cancelled
  }
}

const OFFLINE = "Can’t reach Sonobolt. Check your connection and try again.";

function readable(body, status) {
  if (body && typeof body.detail === "string") return body.detail;
  return status >= 500 ? "Sonobolt is having a problem. Please try again in a few minutes." : "That request was not accepted.";
}

async function call(path, init) {
  let res;
  try {
    res = await fetch(BASE + path, { cache: "no-store", ...init });
  } catch {
    throw new ApiError(OFFLINE, 0);
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(readable(body, res.status), res.status);
  return body;
}

const post = (path, data) => call(path, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: data ? JSON.stringify(data) : undefined,
});

const real = {
  validId: (id) => /^[0-9a-f]{32}$/.test(id),
  config: () => call("/api/config"),
  quote: (data) => post("/api/quote", data),
  parse: (data) => post("/api/parse", data),
  job: (id) => call(`/api/jobs/${id}`),
  withdraw: (id) => post(`/api/jobs/${id}/withdraw`),

  // XHR, because fetch cannot report upload progress. Returns { done: Promise<job>, abort }.
  createJob(form, onProgress) {
    const xhr = new XMLHttpRequest();
    const done = new Promise((resolve, reject) => {
      xhr.open("POST", `${BASE}/api/jobs`);
      xhr.upload.onprogress = (e) => { if (e.lengthComputable) onProgress(e.loaded, e.total); };
      xhr.onload = () => {
        let body = null;
        try { body = JSON.parse(xhr.responseText); } catch { /* an error page, handled below */ }
        if (xhr.status === 201 && body && body.id) resolve(body);
        else reject(new ApiError(readable(body, xhr.status), xhr.status));
      };
      xhr.onerror = () => reject(new ApiError("The upload stopped before it finished. Check your connection and try again.", 0));
      xhr.onabort = () => reject(new ApiError("Upload cancelled.", -1));
      xhr.send(form);
    });
    return { done, abort: () => xhr.abort() };
  },

  mixUrl: (result) => BASE + result.download_url,
  downloadUrl: (result) => `${BASE}${result.download_url}?download=1`,
  invoiceUrl: (invoice) => BASE + invoice.html_url,
  legalUrl: (doc) => `${BASE}/${doc}`,
};

// The fake is loaded only on request, so it costs real customers nothing.
export const api = local && query.has("fake") ? (await import("./fake.js")).fake(query) : real;
