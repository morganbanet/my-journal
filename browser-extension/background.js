// Passes the login card's requests to the My Journal app, through its small helper program.
// The page's address always comes from the browser (sender.url), never from the page itself.
const HOST = "com.myjournal.autofill";
// Firefox's API that returns promises is `browser` (its `chrome` takes callbacks); Chrome's `chrome` returns them itself.
const api = globalThis.browser || chrome;
const TYPES = new Set(["query", "unlock", "fill"]);
const CAPTURE_MS = 3 * 60 * 1000;           // how long a sign-in waits to be offered for saving
const USER_MS = 5 * 60 * 1000;
const CHOSEN_MS = 2 * 60 * 1000;            // a login picked on step one, for the password on step two              // a username from the first step of a two-step sign-in
let port = null;
let next = 0;
const waiting = new Map();

function connect() {
  if (port) return port;
  port = chrome.runtime.connectNative(HOST);
  port.onMessage.addListener((msg) => {
    const reply = waiting.get(msg.rid);
    if (reply) {
      waiting.delete(msg.rid);
      delete msg.rid;
      reply(msg);
    }
  });
  port.onDisconnect.addListener(() => {
    void chrome.runtime.lastError;           // the helper isn't installed, or it stopped
    port = null;
    for (const reply of waiting.values()) reply({ error: "no-app" });
    waiting.clear();
  });
  return port;
}

function askApp(req) {
  return new Promise((resolve) => {
    const rid = ++next;
    waiting.set(rid, resolve);
    try {
      connect().postMessage({ rid, req });
    } catch (e) {
      waiting.delete(rid);
      resolve({ error: "no-app" });
    }
  });
}

// A sign-in just sent, kept per tab in the browser's memory only (never written to disk), until it's
// offered for saving on the page that follows, turned down, or a few minutes pass.
const store = (api.storage && api.storage.session) || memoryStore();
function memoryStore() {                     // (a browser without session storage: kept in this page's memory)
  const m = new Map();
  return {
    async get(k) { return m.has(k) ? { [k]: m.get(k) } : {}; },
    async set(o) { for (const [k, v] of Object.entries(o)) m.set(k, v); },
    async remove(ks) { for (const k of [].concat(ks)) m.delete(k); },
  };
}
async function getKept(name, tabId, ms) {
  const key = `${name}:${tabId}`;
  const v = (await store.get(key))[key];
  if (!v) return null;
  if (Date.now() - v.time > ms) {
    await store.remove(key);
    return null;
  }
  return v;
}
const forget = (tabId) => store.remove(`signin:${tabId}`);

async function handle(msg, sender) {
  const tab = sender.tab.id;
  switch (msg.type) {
    case "query":
    case "unlock":
      return askApp({ type: msg.type, url: sender.url });
    case "fill": {
      const r = await askApp({ type: "fill", url: sender.url, id: String(msg.id || ""), first_step: !!msg.firstStep });
      if (r.password != null && msg.firstStep) {   // filled a username-only page: for the password page next
        await store.set({ [`chosen:${tab}`]: { id: String(msg.id || ""), time: Date.now() } });
      }
      return r;
    }
    case "chosen": {                           // a login picked on the page before (the app still checks the site)
      const c = await getKept("chosen", tab, CHOSEN_MS);
      await store.remove(`chosen:${tab}`);
      return c ? { id: c.id } : {};
    }
    case "remember-user":                      // step one of a two-step sign-in
      await store.set({ [`user:${tab}`]: { user: String(msg.user || ""), time: Date.now() } });
      return {};
    case "signed-in": {                        // a sign-in was sent: what was typed, and where
      let user = String(msg.user || "");
      if (!user) user = ((await getKept("user", tab, USER_MS)) || {}).user || "";
      const password = String(msg.password || "");
      if (!password) return {};
      const names = (Array.isArray(msg.names) ? msg.names : []).slice(0, 4).map((n) => String(n || "").slice(0, 150));
      await store.set({ [`signin:${tab}`]: { url: sender.url, user, password, names, time: Date.now() } });
      return {};
    }
    case "offer-save": {                       // the page after it: worth offering to save?
      // Offered again on each page that follows until it's answered (Save, Not now, never) or a few minutes
      // pass, so a sign-in that goes on to another site (Google, then YouTube) doesn't lose the card.
      const s = await getKept("signin", tab, CAPTURE_MS);
      if (!s) return {};
      const r = await askApp({ type: "check", url: s.url, user: s.user, password: s.password, names: s.names || [] });
      if (!r.offer) {
        await forget(tab);
        return {};
      }
      return { offer: r.offer, site: r.site, user: s.user, theme: r.theme };
    }
    case "save": {
      const s = await getKept("signin", tab, CAPTURE_MS);
      if (!s) return {};
      const r = await askApp({ type: "save", url: s.url, user: s.user, password: s.password, names: s.names || [] });
      if (r.saved) await forget(tab);
      return r;
    }
    case "never": {
      const s = await getKept("signin", tab, CAPTURE_MS);
      await forget(tab);
      return s ? askApp({ type: "never", url: s.url }) : {};
    }
    case "forget":                             // turned down, or the sign-in didn't work
      await forget(tab);
      return {};
  }
  return {};
}

// ---- the menu under the toolbar button (popup.html): all your logins, and the setting
async function activeTab() {
  const [tab] = await api.tabs.query({ active: true, currentWindow: true });
  return tab || null;
}

// Once you've typed your journal's password in the menu, My Journal hands back a pass for it. It's kept in
// the browser's session memory (never on disk, gone when the browser closes) and never shown to the menu.
const menuPass = async () => (await store.get("menuPass")).menuPass || "";

async function handleMenu(msg) {
  switch (msg.type) {
    case "settings":
      return askApp({ type: "settings" });
    case "set-ask":
      return askApp({ type: "set-ask", on: !!msg.on });
    case "list": {
      const tab = await activeTab();         // its address: the browser lets the menu see it (activeTab)
      const url = (tab && tab.url) || "";
      if (msg.password) {                    // the password itself is never kept
        const r = await askApp({ type: "list", url, password: String(msg.password) });
        if (r.pass) await store.set({ menuPass: r.pass });
        delete r.pass;
        return r;
      }
      const pass = await menuPass();
      if (!pass) return { need_password: true };
      const r = await askApp({ type: "list", url, pass });
      if (r.need_password) await store.remove("menuPass");   // My Journal restarted, or the password changed
      return r;
    }
    case "lock": {
      const pass = await menuPass();
      await store.remove("menuPass");
      if (pass) await askApp({ type: "menu-lock", pass });
      return { locked: true };
    }
    case "generate":                           // the password maker (works locked: it shows nothing of yours)
      return askApp({ type: "generate", options: msg.options || {} });
    case "copy-new":
      return askApp({ type: "copy-new", password: String(msg.password || "") });
    case "copy":
      return askApp({ type: "copy", id: String(msg.id || ""), what: msg.what === "user" ? "user" : "password",
                      pass: await menuPass() });
    case "fill-tab": {
      const tab = await activeTab();
      if (!tab) return { error: "no-tab" };
      await askApp({ type: "menu-open", pass: await menuPass() });   // Passwords open for the fill
      try {
        return await api.tabs.sendMessage(tab.id, { type: "fill-now", id: String(msg.id || "") }, { frameId: 0 });
      } catch (e) {
        return { error: "no-form" };
      }
    }
  }
  return {};
}

const KINDS = new Set([...TYPES, "chosen", "remember-user", "signed-in", "offer-save", "save", "never", "forget"]);
const MENU = new Set(["settings", "set-ask", "list", "lock", "copy", "fill-tab"]);
const keepTheme = (r) => {                     // so the menu wears the journal's theme straight away next time
  if (r && r.theme) chrome.storage.local.set({ theme: r.theme });
  return r;
};
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (!msg || sender.id !== chrome.runtime.id) return false;
  if (String(sender.url || "").startsWith(chrome.runtime.getURL(""))) {   // the extension's own menu page
    if (!MENU.has(msg.type)) return false;
    handleMenu(msg).then((r) => reply(keepTheme(r)), () => reply({ error: "failed" }));
    return true;
  }
  if (!sender.tab || !sender.url || !KINDS.has(msg.type)) return false;
  handle(msg, sender).then((r) => reply(keepTheme(r)), () => reply({ error: "failed" }));
  return true;                                // the answer comes later
});
chrome.tabs.onRemoved.addListener((tab) => store.remove([`signin:${tab}`, `user:${tab}`, `chosen:${tab}`]));
