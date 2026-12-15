// The menu under the toolbar button: every login My Journal keeps (never their passwords), and the
// "ask before every fill" setting. All of it comes from the app, which checks everything again.
const MJ = MyJournalTheme;
const paper = document.getElementById("paper");
const root = document.getElementById("root");
let theme = null;
let logins = [];
let askEachFill = false;
let search = "";

const send = (msg) => new Promise((resolve) => {
  chrome.runtime.sendMessage(msg, (r) => {
    r = chrome.runtime.lastError ? { error: "no-app" } : r || {};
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
    :root { --paper: ${T.paper}; --red: ${T.red}; --ink: ${T.ink}; --pencil: ${T.pencil}; --rule: ${MJ.rgba(T.line, .45)}; --here: ${MJ.rgba(T.select, .55)}; }`;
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
      say("Type your journal's password in My Journal to turn this off.");
      const r = await send({ type: "set-ask", on: false });
      askEachFill = !!r.ask;
    } else {
      const r = await send({ type: "set-ask", on: true });
      askEachFill = !!r.ask;
      say(askEachFill ? "My Journal will ask for your password before every fill." : "");
    }
    sw.classList.toggle("on", askEachFill);
  });
  sw.append(el("span", "knob"), el("span", null, "Ask for my journal's password before every fill"));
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
        say(askEachFill ? "Type your journal's password in My Journal…" : "Filling in…");
        const r = await send({ type: "fill-tab", id: l.id });
        if (r && r.ok) window.close();
        else say(r && r.error === "no-form" ? "There's no sign-in form on this page." : "");
      }));
    }
    acts.append(button("link", "copy password", async () => {
      say(askEachFill ? "Type your journal's password in My Journal…" : "");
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

// Locked, every time the menu opens: nothing about your logins shows until your journal's password is typed.
function locked(error = "") {
  const form = el("form", "unlock");
  const field = el("input", "search");
  field.type = "password";
  field.placeholder = "your journal's password";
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
      err.textContent = r.wrong ? "That isn't your journal's password." : "";
      field.focus();
    } else {
      render(r);
    }
  });
  const lockRow = el("div", "lockrow");
  lockRow.append(padlock(), el("div", "text", "Your logins are locked. Type your journal's password to see them."));
  page("Your logins", lockRow, form);
  field.focus();
}

function render(r) {
  if (r.error === "no-app") {
    return page("My Journal", el("div", "text", "My Journal isn't running. Open it (the tray is fine), then try again."));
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
      "No logins yet. Sign in to a site, and My Journal offers to keep the login."), settingSwitch());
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
  lock.title = "Lock: type your journal's password to see your logins again";
  lock.append(padlock(true), el("span", null, "lock"));
  page("Your logins", lock, box, list, status, settingSwitch(),
       el("div", "small note", "Unlocked until you close the browser, or lock it."));
  box.focus();
}

(async () => {
  theme = (await (globalThis.browser || chrome).storage.local.get("theme")).theme || null;   // (Firefox: `browser`)
  dress();
  page("Your logins", el("div", "small", "Asking My Journal…"));
  const r = await send({ type: "settings" });   // is My Journal there? (says nothing about your logins)
  if (r.error) return render(r);
  if (!r.has_logins) return render({ logins: [], ask: r.ask });
  render(await send({ type: "list" }));          // still unlocked from earlier in this browser session?
})();
