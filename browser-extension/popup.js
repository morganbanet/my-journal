// The menu under the toolbar button: every login My Journal keeps (never their passwords), and the
// "ask before every fill" setting. All of it comes from the app, which checks everything again.
const MJ = MyJournalTheme;
const paper = document.getElementById("paper");
const root = document.getElementById("root");
let theme = null;
let logins = [];
let askEachFill = false;
let usesPin = false;                           // the journal opens with a 4-digit PIN, not a password
const secret = () => (usesPin ? "PIN" : "journal's password");
let search = "";
const storage = (globalThis.browser || chrome).storage.local;   // (Firefox: `browser`)

const send = (msg) => new Promise((resolve) => {
  chrome.runtime.sendMessage(msg, (r) => {
    r = chrome.runtime.lastError ? { error: "no-app" } : r || {};
    if (typeof r.pin === "boolean") usesPin = r.pin;
    if (r.theme && JSON.stringify(r.theme) !== JSON.stringify(theme)) {
      theme = r.theme;
      dress();
    }
    resolve(r);
  });
});

function dress() {
  const T = Object.assign({}, MJ.CLASSIC, theme || {});
  document.getElementById("theme").textContent = MJ.css(T) + `
    body { background: ${T.paper}; }
    :root { --paper: ${T.paper}; --red: ${T.red}; --ink: ${T.ink}; --pencil: ${T.pencil}; --rule: ${MJ.rgba(T.line, .45)}; --here: ${MJ.rgba(T.select, .55)};
      --light: ${MJ.rgba(T.paper_light, .78)}; --hint: ${MJ.rgba(T.ink, .27)}; --track: ${MJ.rgba(T.ink, .18)};
      --chip: ${MJ.rgba(T.ink, .35)}; --chip-hot: ${MJ.rgba(T.ink, .59)}; --box: ${MJ.rgba(T.ink, .47)};
      --box-hot: ${MJ.rgba(T.ink, .67)}; --wash: ${MJ.rgba(T.ink, .07)}; --red-wash: ${MJ.rgba(T.red, .12)};
      --red-hot: ${T.red_hot}; --paper-light: ${T.paper_light};
      --mark: ${MJ.rgba(T.red, .3)}; }`;
  root.className = `mj ${T.kind}`;
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

function button(cls, text, onClick) {
  const b = el("button", cls, text);
  b.type = "button";
  b.addEventListener("click", (e) => { e.preventDefault(); onClick(b); });
  return b;
}

function page(title, ...parts) {
  paper.replaceChildren(el("div", "title", title), ...parts);
}

let status = null;
function say(text) {
  if (status) status.textContent = text;
}

function settingSwitch() {
  const foot = el("div", "foot");
  const sw = button(`switch${askEachFill ? " on" : ""}`, "", async () => {
    if (askEachFill) {
      say(`Type your ${secret()} in My Journal to turn this off.`);
      const r = await send({ type: "set-ask", on: false });
      askEachFill = !!r.ask;
    } else {
      const r = await send({ type: "set-ask", on: true });
      askEachFill = !!r.ask;
      say(askEachFill ? "My Journal will ask for your password before every fill." : "");
    }
    sw.classList.toggle("on", askEachFill);
  });
  sw.append(el("span", "knob"), el("span", null, `Ask for my ${secret()} before every fill`));
  foot.append(sw, el("div", "small", "Copying a password from here asks too."));
  return foot;
}

function showList() {
  const q = search.trim().toLowerCase();
  const shown = logins.filter((l) => !q || `${l.site} ${l.user} ${l.url}`.toLowerCase().includes(q))
    .sort((a, b) => (b.fits - a.fits));               // the ones for this page first
  const list = el("div", "list");
  for (const l of shown) {
    const item = el("div", `item${l.fits ? " here" : ""}`);
    const who = el("div", "who");
    who.append(el("span", "site", l.site || "(no name)"));
    if (l.user) who.append(el("span", "user", l.user));
    const acts = el("div", "acts");
    if (l.fits) {
      acts.append(button("link", "fill", async () => {
        say(askEachFill ? `Type your ${secret()} in My Journal…` : "Filling in…");
        const r = await send({ type: "fill-tab", id: l.id });
        if (r && r.ok) window.close();
        else say(r && r.error === "no-form" ? "There's no sign-in form on this page." : "");
      }));
    }
    acts.append(button("link", "copy password", async () => {
      say(askEachFill ? `Type your ${secret()} in My Journal…` : "");
      const r = await send({ type: "copy", id: l.id, what: "password" });
      say(r.copied ? "Password copied. It's cleared from the clipboard in 30 seconds." : "");
    }));
    if (l.user) {
      acts.append(button("link", "copy username", async () => {
        const r = await send({ type: "copy", id: l.id, what: "user" });
        say(r.copied ? "Username copied." : "");
      }));
    }
    if (l.url) acts.append(button("link", "open", () => { chrome.tabs.create({ url: l.url }); window.close(); }));
    item.append(who, acts);
    list.append(item);
  }
  if (!shown.length) list.append(el("div", "small", q ? "Nothing matches." : ""));
  return list;
}

function padlock(small = false) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", small ? "padlock small-lock" : "padlock");
  svg.setAttribute("viewBox", "0 0 40 48");
  svg.innerHTML = `<path d="M11 21 V14 a9 9 0 0 1 18 0 V21" fill="none" stroke="currentColor" stroke-width="4.5"/>
    <rect x="5" y="20" width="30" height="25" rx="4" fill="currentColor"/>
    <circle cx="20" cy="30.5" r="3.4" fill="var(--paper)"/><rect x="18.4" y="31" width="3.2" height="7.5" rx="1.4" fill="var(--paper)"/>`;
  return svg;
}

// Locked, every time the menu opens: nothing about your logins shows until your journal's password (or PIN) is typed.
function locked(error = "") {
  const form = el("form", "unlock");
  const field = el("input", "search");
  field.type = "password";
  field.placeholder = `your ${secret()}`;
  if (usesPin) {                              // four digits: they're checked as soon as the last one's in
    field.maxLength = 4;
    field.inputMode = "numeric";
    field.addEventListener("input", () => { if (/^[0-9]{4}$/.test(field.value)) form.requestSubmit(); });
  }
  field.autocomplete = "off";
  const err = el("div", "status err", error);
  const row = el("div", "row");
  const go = el("button", "btn main", "Unlock");
  go.type = "submit";
  row.append(go);
  form.append(field, err, row);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const pw = field.value;
    field.value = "";                          // not kept here a moment longer than needed
    if (!pw) return field.focus();
    go.disabled = true;
    err.textContent = "Checking…";
    const r = await send({ type: "list", password: pw });
    go.disabled = false;
    if (r.need_password) {
      err.textContent = r.wait || (r.wrong ? `That isn't your ${secret()}.` : "");
      field.focus();
    } else {
      render(r);
    }
  });
  const lockRow = el("div", "lockrow");
  lockRow.append(padlock(), el("div", "text", `Your logins are locked. Type your ${secret()} to see them.`));
  page("Your logins", lockRow, form, makerLink());
  field.focus();
}

const KINDS = [["upper", "A–Z"], ["lower", "a–z"], ["digits", "0–9"], ["symbols", "symbols  # % & ?"],
               ["extended", "extended ASCII  é ß ¿"]];
const CASES = [["lower", "lower"], ["title", "Title"], ["upper", "UPPER"], ["mixed", "mIxEd"]];
const SEPS = [["-", "-"], [" ", "space"], [".", "."], ["_", "_"], ["", "none"]];

function makerLink() {
  return button("link makerlink", "make a strong password", () => showMaker());
}

// Copying without My Journal: the clipboard API, or else the older way (both allowed by "clipboardWrite")
async function browserCopy(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (e) {
    const box = el("textarea");
    box.value = text;
    box.style.cssText = "position: fixed; left: -9999px; top: 0;";
    document.body.append(box);
    box.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (e2) {
      ok = false;
    }
    box.remove();
    return ok;
  }
}

function strength(bits) {
  return bits < 50 ? "weak" : bits < 70 ? "fair" : bits < 100 ? "strong" : "very strong";
}

// The password maker: a strong password or passphrase to paste anywhere, made right here (maker.js), so it
// works whether or not My Journal is running. Copying goes through My Journal when it can (cleared from the
// clipboard after 30 seconds, kept out of clipboard history); otherwise the browser copies it.
async function showMaker() {
  const opts = MJMaker.clean((await storage.get("maker")).maker);
  const out = el("div", "pw", "…");
  status = el("div", "status");
  const info = el("div", "info");
  const strong = el("span", "small", "");
  info.append(strong, button("link another", "make another", () => make()));
  const tabs = el("div", "tabs");
  const tab = {};
  for (const kind of ["password", "passphrase"]) {
    tab[kind] = button("tab", kind, () => { if (opts.kind !== kind) { opts.kind = kind; build(); make(); } });
    tabs.append(tab[kind]);
  }
  const range = el("input");
  range.type = "range";
  const num = el("span", "num");
  const lbl = el("span", "lbl");
  const lenRow = el("div", "lenrow");
  lenRow.append(lbl, range, num);
  const fill = () => {                           // the slider's red part, up to the knob, as in the app
    const [, lo, hi] = span();
    range.style.setProperty("--at", `${((+range.value - lo) / (hi - lo)) * 100}%`);
  };
  const choices = el("div");
  const span = () => opts.kind === "passphrase" ? ["words", 1, 40] : ["length", 1, 128];

  function chips(kind, list, title) {
    const row = el("div", "chiprow");
    row.append(el("span", "lbl", title));
    for (const [val, label] of list) {
      const c = button(`chip${opts[kind] === val ? " on" : ""}`, label, () => { opts[kind] = val; build(); make(); });
      row.append(c);
    }
    return row;
  }
  function check(key, label, wide) {
    const l = el("label", `${wide ? "wide" : ""}${opts[key] ? " on" : ""}`);
    const c = el("input");
    c.type = "checkbox";
    c.checked = !!opts[key];
    c.addEventListener("change", () => {
      if (!c.checked && KINDS.some(([k]) => k === key) && KINDS.filter(([k]) => opts[k]).length === 1) {
        c.checked = true;
        return say("It needs at least one kind of character.");
      }
      opts[key] = c.checked;
      l.classList.toggle("on", c.checked);
      make();
    });
    l.append(c, el("span", null, label));
    return l;
  }
  function build() {                             // the choices for a password, or for a passphrase
    const [key, lo, hi] = span();
    lbl.textContent = key;
    range.min = lo;
    range.max = hi;
    range.value = num.textContent = opts[key];
    fill();
    for (const kind of ["password", "passphrase"]) tab[kind].classList.toggle("on", opts.kind === kind);
    if (opts.kind === "passphrase") {
      choices.replaceChildren(chips("case", CASES, "case"), chips("sep", SEPS, "between words"));
    } else {
      const kinds = el("div", "kinds");
      for (const [k, label] of KINDS) kinds.append(check(k, label, k === "extended"));
      choices.replaceChildren(kinds);
    }
  }
  let current = "";
  let asked = 0;
  async function make() {
    const n = ++asked;
    let r;
    try {
      r = await MJMaker.make(opts);
    } catch (e) {
      return say("The word list didn't load. Try again.");
    }
    if (n !== asked) return;                     // a newer one's on its way
    current = r.password;
    out.textContent = current;
    out.classList.toggle("long", current.length > 120);
    Object.assign(opts, r.options);
    storage.set({ maker: Object.assign({}, opts) });
    strong.textContent = `${strength(r.bits)}: about ${r.bits} bits`;
    const [key] = span();
    range.value = num.textContent = opts[key];
    fill();
    say("");
  }
  range.addEventListener("input", () => { opts[span()[0]] = +range.value; num.textContent = range.value; fill(); make(); });
  let back = 0;
  const copy = button("btn main copy", "Copy", async () => {
    if (!current) return;
    const text = current;
    const r = await send({ type: "copy-new", password: text });
    let ok = !!r.copied;
    if (ok) {
      say("");
    } else if ((ok = await browserCopy(text))) {  // My Journal isn't there: the browser copies it
      say("My Journal isn't running, so it stays on the clipboard until you copy something else.");
    } else {
      say("That didn't copy. Select it above and copy it yourself.");
    }
    if (ok) {                                    // the button says so for a moment, as in the app
      copy.textContent = "Copied";
      clearTimeout(back);
      back = setTimeout(() => { copy.textContent = "Copy"; }, 1800);
    }
  });
  const row = el("div", "row makerrow");
  row.append(button("btn", "Back", () => start()), copy);
  const intro = el("div", "text intro", "Copy it to paste anywhere. It's cleared from the clipboard after 30 seconds.");
  document.body.classList.add("wide");           // the app's box is a little wider than the menu
  page("Make a strong password", intro, tabs, out, info, lenRow, choices, row, status);
  build();
  make();
}

function render(r) {
  if (r.error === "no-app") {
    return page("My Journal", el("div", "text", "My Journal isn't running. Open it (the tray is fine), then try again."),
                makerLink());
  }
  if (r.error === "older") {
    return page("Your logins", el("div", "text",
      "Open the Passwords tab in My Journal once first: your logins are still on the separate password " +
      "from an earlier version."));
  }
  if (r.need_password) return locked();
  askEachFill = !!r.ask;
  logins = r.logins || [];
  if (!logins.length && r.has_logins !== true) {
    return page("Your logins", el("div", "text",
      "No logins yet. Sign in to a site, and My Journal offers to keep the login."), makerLink(), settingSwitch());
  }
  const box = el("input", "search");
  box.placeholder = `search ${logins.length} login${logins.length === 1 ? "" : "s"}…`;
  box.value = search;
  status = el("div", "status");
  let list = showList();
  box.addEventListener("input", () => {
    search = box.value;
    const fresh = showList();
    list.replaceWith(fresh);
    list = fresh;
  });
  const lock = button("lockbtn", "", async () => {
    await send({ type: "lock" });
    search = "";
    locked();
  });
  lock.title = `Lock: type your ${secret()} to see your logins again`;
  lock.append(padlock(true), el("span", null, "lock"));
  page("Your logins", lock, box, list, status, makerLink(), settingSwitch(),
       el("div", "small note", "Unlocked until you close the browser, or lock it."));
  box.focus();
}

async function start() {
  document.body.classList.remove("wide");
  search = "";
  page("Your logins", el("div", "small", "Asking My Journal…"));
  const r = await send({ type: "settings" });   // is My Journal there? (says nothing about your logins)
  if (r.error) return render(r);
  if (!r.has_logins) return render({ logins: [], ask: r.ask });
  render(await send({ type: "list" }));          // still unlocked from earlier in this browser session?
}

(async () => {
  theme = (await (globalThis.browser || chrome).storage.local.get("theme")).theme || null;   // (Firefox: `browser`)
  dress();
  start();
})();
