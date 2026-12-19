(() => {
  if (window.__formaiLoaded) return;
  window.__formaiLoaded = true;

  const SKIP_TYPES = new Set(["password", "hidden", "file", "submit", "button", "reset", "image", "radio"]);
  const CARD_RE = /card|cc-?(num|number|exp|csc|cvc|cvv|name)|cvv|cvc|csc|iban|routing|account.?number/i;

  const clean = (s) => (s || "").replace(/\s+/g, " ").trim().slice(0, 200);

  function visible(el) {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none";
  }

  function isPayment(el) {
    const ac = el.getAttribute("autocomplete") || "";
    if (ac.split(/\s+/).some((t) => t.startsWith("cc-"))) return true;
    return CARD_RE.test([el.name, el.id, el.getAttribute("aria-label"), el.placeholder].join(" "));
  }

  function labelFor(el) {
    if (el.id) {
      const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (l) return clean(l.textContent);
    }
    const wrap = el.closest("label");
    if (wrap) {
      const c = wrap.cloneNode(true);
      c.querySelectorAll("input,select,textarea").forEach((n) => n.remove());
      if (clean(c.textContent)) return clean(c.textContent);
    }
    const lb = el.getAttribute("aria-labelledby");
    if (lb) {
      const t = lb.split(/\s+/).map((id) => document.getElementById(id)?.textContent || "").join(" ");
      if (clean(t)) return clean(t);
    }
    // Nearest preceding text: previous siblings, then climb a few levels.
    let node = el;
    for (let hops = 0; node && hops < 4; hops++, node = node.parentElement) {
      let prev = node.previousSibling;
      while (prev) {
        const t = clean(prev.textContent);
        if (t && !(prev.querySelector && prev.querySelector("input,select,textarea"))) return t;
        prev = prev.previousSibling;
      }
    }
    return "";
  }

  function collect() {
    document.querySelectorAll("[data-formai-idx]").forEach((n) => n.removeAttribute("data-formai-idx"));
    const out = [];
    document.querySelectorAll("input, textarea, select").forEach((el) => {
      const type = (el.type || "").toLowerCase();
      if (SKIP_TYPES.has(type) || el.disabled || el.readOnly) return;
      if (!visible(el) || isPayment(el)) return;
      const index = out.length;
      el.setAttribute("data-formai-idx", String(index));
      out.push({
        index,
        tag: el.tagName.toLowerCase(),
        type: type || el.tagName.toLowerCase(),
        name: el.name || "",
        id: el.id || "",
        placeholder: el.placeholder || "",
        aria_label: el.getAttribute("aria-label") || "",
        label: labelFor(el),
      });
    });
    return out;
  }

  // Native setter so React/Vue controlled inputs see the change.
  function setNative(el, value) {
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype
      : el.tagName === "SELECT" ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(el, value);
  }

  function toIsoDate(v) {
    const m = String(v).match(/^(\d{1,2})[\/-](\d{1,2})[\/-](\d{4})$/);
    if (m) return `${m[3]}-${m[1].padStart(2, "0")}-${m[2].padStart(2, "0")}`;
    return /^\d{4}-\d{2}-\d{2}$/.test(v) ? v : null;
  }

  function fill(el, raw) {
    const value = String(raw);
    const type = (el.type || "").toLowerCase();
    if (type === "checkbox") {
      el.checked = /^(yes|true|1|y|x)$/i.test(value);
    } else if (el.tagName === "SELECT") {
      const want = value.toLowerCase();
      const opt = [...el.options].find((o) => o.value.toLowerCase() === want || o.text.trim().toLowerCase() === want)
        || [...el.options].find((o) => want && o.text.toLowerCase().includes(want));
      if (!opt) return false;
      setNative(el, opt.value);
    } else if (type === "date") {
      const iso = toIsoDate(value);
      if (!iso) return false;
      setNative(el, iso);
    } else {
      setNative(el, value);
    }
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }

  chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
    if (msg.type === "formai-collect") {
      reply(collect());
    } else if (msg.type === "formai-apply") {
      let filled = 0;
      for (const r of msg.results || []) {
        const el = document.querySelector(`[data-formai-idx="${r.index}"]`);
        if (!el || r.value == null || r.value === "") continue;
        if (!fill(el, r.value)) continue;
        filled++;
        const color = r.band === "auto_fill" ? "#16a34a" : "#f59e0b";
        el.style.outline = `2px solid ${color}`;
        el.style.outlineOffset = "1px";
        el.title = `FormAI: ${r.band === "auto_fill" ? "auto-filled" : "needs review"} (${Math.round((r.confidence || 0) * 100)}%)`;
      }
      reply({ filled });
    }
    return false;
  });
})();
