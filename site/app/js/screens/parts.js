// Pieces shared by several screens.
import { h, cells } from "../dom.js";
import { fmtWhen } from "../jobview.js";

export const button = (label, onclick, kind = "primary", extra = {}) =>
  h("button.btn", { type: "button", class: kind, onclick, ...extra }, label);

export const linkButton = (label, href, kind = "primary", extra = {}) =>
  h("a.btn", { href, class: kind, ...extra }, label);

// A screen that has one thing to say and something to do about it.
export function messageScreen(title, body, actions = []) {
  return h("div.message",
    h("h1.title", null, title),
    [body].flat().map((line) => (typeof line === "string" ? h("p.lede", null, line) : line)),
    actions.length ? h("div.actions", null, actions) : null);
}

export function lanesEl(lanes) {
  return h("ol.lanes", null, lanes.map((lane) => {
    const running = lane.state === "running";
    return h("li.lane", { "data-state": lane.state },
      h("div.lane-head", null,
        h("span.lane-label", null, lane.label),
        h("span.lane-tally.num", null, lane.tally)),
      h("div.cells", {
        role: "progressbar",
        "aria-label": lane.label,
        "aria-valuemin": 0,
        "aria-valuemax": 100,
        "aria-valuenow": Math.round(lane.progress * 100),
        "aria-valuetext": lane.tally || "Not started",
      }, cells(lane.count, lane.lit, { active: running || lane.state === "held" })),
      running ? h("p.lane-what", null, lane.what) : null);
  }));
}

function shareRow(url, ctx) {
  const status = h("span.small", { role: "status" });
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url);
      status.textContent = "Link copied.";
    } catch {
      field.select();
      status.textContent = "Press copy on your keyboard or menu.";
    }
  };
  const field = h("input.link-field.num", { value: url, readonly: true, "aria-label": "Private link to this mix", onfocus: (e) => e.target.select() });
  return h("div.share",
    field,
    h("div.actions", null,
      button("Copy link", copy, "secondary"),
      navigator.share ? button("Share link", () => navigator.share({ title: "My Sonobolt mix", url }).catch(() => {}), "secondary") : null),
    status);
}

export function mixLink(id) {
  return `${location.origin}${location.pathname}#/mix/${id}`;
}

export function leaveBlock(id, ctx, { heading, text }) {
  return h("section.block.o6", { "aria-label": heading },
    h("h2.sub", null, heading),
    h("p", null, text),
    shareRow(mixLink(id), ctx),
    h("p.small", null, "Anyone with this link can open your mix, so treat it like a password. It is also saved on this device under ",
      h("a", { href: "#/mixes" }, "Your mixes"), "."));
}

// Terms 10.10: a withdraw function until delivery, in two steps.
export function withdrawBlock(id, ctx, onDone) {
  const err = h("p.error", { role: "alert" });
  const b = h("button.textbtn", { type: "button" }, "Withdraw from contract here");
  let armed = false;
  b.addEventListener("click", async () => {
    if (!armed) {
      armed = true;
      b.textContent = "Confirm withdrawal";
      b.classList.add("armed");
      note.textContent = "This stops the job. Nothing is owed for it.";
      return;
    }
    b.disabled = true;
    try {
      onDone(await ctx.api.withdraw(id));
    } catch (e) {
      b.disabled = false;
      err.textContent = e.message;
    }
  });
  const note = h("p.small", null, "You can withdraw until the mix is delivered.");
  return h("section.withdraw", null, b, note, err);
}

export function invoiceBlock(invoice, api) {
  if (!invoice) return null;
  const finalised = invoice.billing === "final";
  const rows = [
    ["Number", invoice.number],
    [finalised ? "Delivered" : "Ordered", finalised ? invoice.delivered_length : invoice.requested_length],
    ["Total", `US$${invoice.total_usd}`],
    finalised && invoice.quoted_total_usd !== invoice.total_usd ? ["Quoted", `US$${invoice.quoted_total_usd}`] : null,
    ["Status", invoice.status === "void" ? "Void: nothing is owed" : invoice.status === "unpaid" ? "Unpaid: nothing is charged until online checkout is on" : invoice.status],
  ].filter(Boolean);
  return h("section.block.o5", { "aria-label": "Invoice" },
    h("h2.sub", null, "Invoice"),
    h("dl.facts", null, rows.map(([k, v]) => [h("dt", null, k), h("dd", { class: k === "Status" ? "" : "num" }, v)])),
    h("p", null, h("a", { href: api.invoiceUrl(invoice), target: "_blank", rel: "noopener" }, "Open the invoice")));
}

export const whenText = (ts) => (ts ? fmtWhen(ts) : "");
