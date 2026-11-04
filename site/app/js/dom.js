// h("button.btn", { onclick, "aria-label": "Play" }, "Play"). Text always goes in as text, never as HTML,
// so a song title cannot inject anything.
const PROPS = new Set(["value", "checked", "disabled", "htmlFor", "type", "min", "max", "step", "href", "src", "id", "name", "rows", "tabIndex"]);

export function h(spec, props, ...kids) {
  if (props instanceof Node || Array.isArray(props) || typeof props === "string") {
    kids.unshift(props);
    props = null;
  }
  const [tag, ...classes] = spec.split(".");
  const node = document.createElement(tag || "div");
  if (classes.length) node.className = classes.join(" ");
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "class") node.className += (node.className ? " " : "") + v;
    else if (PROPS.has(k)) node[k] = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...kids.flat(Infinity).filter((c) => c != null && c !== false));
  return node;
}

export function icon(d, size = 24) {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", size);
  svg.setAttribute("height", size);
  svg.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(NS, "path");
  p.setAttribute("d", d);
  p.setAttribute("fill", "currentColor");
  svg.append(p);
  return svg;
}

export const ICONS = {
  play: "M8 4v16l13-8z",
  pause: "M6 4h4v16H6zM14 4h4v16h-4z",
  prev: "M5 5h2.500v14H5zM20 5v14L9 12z",
  next: "M16.500 5H19v14h-2.500zM4 5l11 7-11 7z",
  grip: "M4 6h16v2H4zM4 11h16v2H4zM4 16h16v2H4z",
  close: "M6.400 5 12 10.600 17.600 5 19 6.400 13.400 12 19 17.600 17.600 19 12 13.400 6.400 19 5 17.600 10.600 12 5 6.400z",
};

export function listen(target, map) {
  for (const [k, v] of Object.entries(map)) target.addEventListener(k, v);
  return () => { for (const [k, v] of Object.entries(map)) target.removeEventListener(k, v); };
}

// A row of slanted segments: the one graphic device of the app (progress, coverage, seek).
export function cells(count, lit, { active = false, flex = null } = {}) {
  return Array.from({ length: count }, (_, i) => {
    const cell = h("i.cell", { class: i < lit ? "on" : active && i === lit ? "now" : "" });
    if (flex) cell.style.flexGrow = flex[i]; // set through the DOM, as a strict CSP blocks style attributes
    return cell;
  });
}
