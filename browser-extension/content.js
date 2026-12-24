// Spots a sign-in form and, if My Journal keeps a login for this site, offers to fill it in.
(() => {
  if (window.__myJournalAutofill) return;
  window.__myJournalAutofill = true;

  let asked = false;          // asked My Journal about this page already
  let dismissed = false;      // "not now"
  let chosen = null;          // the login filled in, for a password box that turns up later (two-step sign-ins)
  let card = null;

  const usable = (el) => {
    if (el.disabled || el.readOnly) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    const s = getComputedStyle(el);
    return s.visibility !== "hidden" && s.display !== "none" && Number(s.opacity) > 0.05;
  };

  // a username box on a page that hasn't asked for the password yet (Amazon, Google, Microsoft…)
  const USERISH = /user|e-?mail|login|logon|identifier|account|phone|ap_email|signin/i;
  function looksLikeUsername(i) {
    const words = [i.autocomplete, i.name, i.id, i.getAttribute("aria-label"), i.placeholder].join(" ");
    if (/search|query|coupon|promo|captcha|code/i.test(words)) return false;
    return i.type === "email" || /\b(username|email)\b/i.test(i.autocomplete || "") || USERISH.test(words);
  }

  function findFields() {
    const inputs = [...document.querySelectorAll("input")].filter(usable);
    const pass = inputs.find((i) => i.type === "password" && i.autocomplete !== "new-password") || null;
    const texty = inputs.filter((i) => /^(text|email|tel|)$/i.test(i.getAttribute("type") || ""));
    let user = null;
    if (pass) {
      const before = texty.filter((i) => i.compareDocumentPosition(pass) & Node.DOCUMENT_POSITION_FOLLOWING);
      const sameForm = before.filter((i) => pass.form && i.form === pass.form);
      user = (sameForm.length ? sameForm : before).pop() || null;
    } else {
      user = texty.find(looksLikeUsername) || null;  // the first step of a two-step sign-in
    }
    if (!pass && !user) return null;
    if (inputs.some((i) => i.type === "password" && i.autocomplete === "new-password") && !pass) return null;
    return { user, pass };
  }

  function setValue(el, value) {
    el.focus();
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    setter.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  let theme = null;             // the journal's theme, as My Journal last said
  let askEachFill = false;      // "ask for my journal's password before every fill"
  let usesPin = false;          // the journal opens with a PIN, not a password
  const secret = () => (usesPin ? "PIN" : "journal's password");
  const ask = (msg) => new Promise((resolve) => {
    try {
      chrome.runtime.sendMessage(msg, (r) => {
        r = chrome.runtime.lastError ? { error: "no-app" } : r || {};
        if (r.theme) theme = r.theme;
        if (typeof r.ask === "boolean") askEachFill = r.ask;
        if (typeof r.pin === "boolean") usesPin = r.pin;
        resolve(r);
      });
    } catch (e) {
      resolve({ error: "no-app" });            // the extension was reloaded: this page's copy is stale
    }
  });

  // ---- the card: a toast at the top right of the page, on the journal's own note paper, closed off from the page
  function closeCard(slide = true) {
    if (!card) return;
    const { host, box } = card;
    card = null;
    if (!slide || matchMedia("(prefers-reduced-motion: reduce)").matches) return host.remove();
    box.classList.add("out");                   // slides back out to the edge, then it's gone
    setTimeout(() => host.remove(), 300);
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
    b.addEventListener("click", (e) => {
      if (!e.isTrusted) return;                 // only a real click, never one a page script makes up
      e.preventDefault();
      e.stopPropagation();
      onClick();
    });
    return b;
  }

  function showCard(title, build) {
    const had = !!card;                         // one card taking another's place: no second slide-in
    closeCard(false);
    const host = document.createElement("my-journal-autofill");
    const root = host.attachShadow({ mode: "closed" });
    const style = document.createElement("style");
    style.textContent = ":host { all: initial; }\n" + MyJournalTheme.css(theme);
    const kind = (theme && theme.kind) || "classic";
    const box = el("div", `card mj ${kind}${had ? " now" : ""}`);
    const paper = el("div", "paper");
    paper.append(button("x", "×", () => { dismissed = true; closeCard(); }));
    paper.append(el("div", "title", title));
    build(paper);
    box.append(paper);
    MyJournalTheme.decorate(box, theme);
    root.append(style, box);
    document.documentElement.append(host);      // not in <body>: a page's own styling can't move it
    card = { host, box };
    const first = root.querySelector(".login, .btn.main");
    if (first) first.focus({ preventScroll: true });
  }

  const site = () => location.hostname.replace(/^www\./, "");

  function offer(logins) {
    showCard("Fill in your login?", (box) => {
      box.append(el("div", "text", logins.length > 1 ? `My Journal has ${logins.length} logins for ${site()}.`
                                                     : `My Journal has your login for ${site()}.`));
      for (const login of logins) {
        const b = button("login", login.user || login.site || "login", () => fill(login));
        if (login.user && login.site) b.append(el("small", null, login.site));
        box.append(b);
      }
      const row = el("div", "row");
      row.append(button("btn", "Not now", () => { dismissed = true; closeCard(); }));
      box.append(row);
    });
  }

  function offerUnlock() {
    showCard("Your logins are locked", (box) => {
      box.append(el("div", "text", `You've a login for ${site()}. Unlock your passwords to fill it in.`));
      const row = el("div", "row");
      row.append(button("btn", "Not now", () => { dismissed = true; closeCard(); }));
      row.append(button("btn main", "Unlock", unlock));
      box.append(row);
    });
  }

  function waitCard(text, title = "My Journal") {
    showCard(title, (box) => box.append(el("div", "text", text)));
  }

  async function unlock() {
    waitCard(`Type your ${secret()} in My Journal…`, "Unlocking");
    const r = await ask({ type: "unlock" });
    if (r.logins && r.logins.length) offer(r.logins);
    else closeCard();
  }

  async function fill(login) {
    const before = findFields() || {};
    if (askEachFill && card) waitCard(`Type your ${secret()} in My Journal to fill it in…`, "Fill in your login?");
    const r = await ask({ type: "fill", id: login.id, firstStep: !!(before.user && !before.pass) });
    if (r.locked) return offerUnlock();
    if (r.error === "insecure") {
      return showCard("Not on this page", (box) => box.append(el("div", "text",
        "This page isn't secure (no https), so My Journal won't fill your password in here.")));
    }
    if (r.password == null && r.user == null) {
      closeCard();
      return false;
    }
    const f = findFields() || {};
    if (f.user && r.user) setValue(f.user, r.user);
    if (f.pass && r.password) setValue(f.pass, r.password);
    chosen = login;
    closeCard();
    return true;
  }

  // "fill" in the extension's menu, for the page this tab is on
  chrome.runtime.onMessage.addListener((msg, sender, reply) => {
    if (sender.id !== chrome.runtime.id || !msg || msg.type !== "fill-now" || window !== window.top) return false;
    if (!findFields()) {
      reply({ error: "no-form" });
      return false;
    }
    dismissed = false;
    fill({ id: String(msg.id || "") }).then((ok) => reply({ ok }));
    return true;
  });

  async function check() {
    if (dismissed || card || (asked && !chosen)) return;
    const f = findFields();
    if (!f) return;
    if (chosen) {                               // the second step of a sign-in: fill the password box too
      if (f.pass && !f.pass.value) {
        const login = chosen;
        chosen = null;
        fill(login);
      }
      return;
    }
    if (asked) return;
    asked = true;
    if (f.pass && !f.pass.value && !f.user) {  // step two of a sign-in where a login was picked on step one
      const c = await ask({ type: "chosen" });
      if (c.id && await fill({ id: c.id })) return;
    }
    const r = await ask({ type: "query" });
    if (dismissed) return;
    if (r.locked) offerUnlock();
    else if (r.logins && r.logins.length) offer(r.logins);
  }

  // ---- saving a login you've just signed in with
  const typedPasswords = () => [...document.querySelectorAll("input[type=password]")].filter((i) => usable(i) && i.value);
  const passwordBoxes = () => [...document.querySelectorAll("input[type=password]")].filter(usable);
  let watching = null;

  // what the page calls its site, for naming a saved login ("Open University", not "open")
  function siteNames() {
    const meta = (sel) => (document.querySelector(sel) || {}).content || "";
    return [meta('meta[property="og:site_name"]'), meta('meta[name="application-name"]'),
            meta('meta[name="apple-mobile-web-app-title"]'), document.title || ""]
      .map((s) => String(s).replace(/\s+/g, " ").trim().slice(0, 150));
  }

  function signedIn(e) {
    if (!e.isTrusted || (card && e.target === card.host)) return;
    const pw = typedPasswords();
    if (!pw.length) {                          // the username step of a two-step sign-in
      const f = findFields();
      if (f && f.user && !f.pass && f.user.value) ask({ type: "remember-user", user: f.user.value });
      return;
    }
    const first = pw[0];
    const before = [...document.querySelectorAll("input")].filter((i) => usable(i) && i.value &&
      /^(text|email|tel|)$/i.test(i.getAttribute("type") || "") &&
      (i.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_FOLLOWING));
    const sameForm = before.filter((i) => first.form && i.form === first.form);
    let user = ((sameForm.length ? sameForm : before).pop() || {}).value || "";
    if (!user && first.form) {                 // the password page often keeps the email in a hidden box
      const hidden = [...first.form.querySelectorAll("input[type=hidden]")]
        .find((i) => i.value && /user|e-?mail|login|account|identifier/i.test(i.name + " " + i.id));
      if (hidden) user = hidden.value;
    }
    // a new or changed password is typed last (sign-up, change password)
    ask({ type: "signed-in", user, password: pw[pw.length - 1].value, names: siteNames() });
    clearInterval(watching);                   // did it work? the sign-in form goes away if it did
    let n = 0;
    watching = setInterval(() => {
      n += 1;
      if (!passwordBoxes().length) {
        clearInterval(watching);
        offerSave();
      } else if (n >= 12) {
        clearInterval(watching);
        if (!typedPasswords().length) ask({ type: "forget" });   // still asking: it didn't work
      }
    }, 500);
  }

  document.addEventListener("submit", signedIn, true);
  document.addEventListener("click", (e) => {
    if (e.target instanceof Element && e.target.closest("button, input[type=submit], input[type=button], [role=button], a")) {
      signedIn(e);
    }
  }, true);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target instanceof HTMLInputElement) signedIn(e);
  }, true);

  async function offerSave() {
    if (window !== window.top) return;
    const r = await ask({ type: "offer-save" });
    if (!r.offer) return;
    const who = r.user ? ` (${r.user})` : "";
    showCard(r.offer === "update" ? "Update this login?" : "Save this login?", (box) => {
      box.append(el("div", "text", r.offer === "update"
        ? `You signed in to ${r.site}${who} with a new password. Keep the new one in My Journal?`
        : `Keep your login for ${r.site}${who} in My Journal?`));
      const row = el("div", "row");
      if (r.offer === "save") row.append(button("link", "never for this site", async () => {
        closeCard();
        await ask({ type: "never" });
      }));
      row.append(button("btn", "Not now", () => { closeCard(); ask({ type: "forget" }); }));
      row.append(button("btn main", r.offer === "update" ? "Update" : "Save", save));
      box.append(row);
    });
  }

  async function save() {
    waitCard(`Saving… (My Journal may ask for your ${secret()})`, "Saving");
    const r = await ask({ type: "save" });
    if (!r.saved) return closeCard();
    waitCard(r.updated ? "The new password is in My Journal." : "Your login is in My Journal now.",
             r.updated ? "Updated" : "Saved");
    setTimeout(closeCard, 2500);
  }

  // a page that follows a sign-in: if it isn't asking for the password again, it worked
  if (window === window.top) {
    setTimeout(() => {
      if (card) return;
      if (passwordBoxes().length) ask({ type: "forget" });
      else offerSave();
    }, 1200);
  }

  let timer = null;
  const soon = () => { clearTimeout(timer); timer = setTimeout(check, 350); };
  new MutationObserver(soon).observe(document.documentElement, { childList: true, subtree: true, attributes: true,
                                                                attributeFilter: ["type", "style", "class", "hidden"] });
  soon();
})();
