// Work that can wait for a quiet moment. The deadline matters: a page that draws every frame (the world) may never be idle.
export const idle = (fn) => (window.requestIdleCallback ? requestIdleCallback(fn, { timeout: 1000 }) : setTimeout(fn, 200));
