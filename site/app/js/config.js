// Deployment settings. Set API_BASE to the engine's host, for example "https://engine.example.com".
// "" means same host, for when the engine serves this app itself.
export const API_BASE = "";

export const POLL_MS = 3000;
export const REVIEW_POLL_MS = 20000;
export const MIXES_KEY = "sonobolt.mixes";
export const MIXES_KEPT = 20;

// Hosts where ?fake and ?api= work. Elsewhere they are ignored, so a link can never point uploads at another server.
export const DEV_HOST = /^(localhost|127\.0\.0\.1|\[::1\])$/;
