// The password maker, on its own in the browser (My Journal needn't be running): a password, or a passphrase
// from the EFF's long word list (eff_large_wordlist.txt, CC BY 3.0 US, www.eff.org/dice). Every pick comes
// from the browser's secure random numbers (crypto.getRandomValues), the same way the app makes them.
const MJMaker = (() => {
  const range = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => String.fromCharCode(a + i)).join("");
  const SETS = [
    ["upper", range(65, 90)],
    ["lower", range(97, 122)],
    ["digits", range(48, 57)],
    ["symbols", "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"],
    ["extended", range(161, 255).replace("\u00ad", "")],   // (not the soft hyphen, which doesn't show)
  ];
  const DEFAULTS = { kind: "password", length: 20, upper: true, lower: true, digits: true, symbols: true,
                     extended: false, words: 2, sep: " ", case: "title" };
  const SEPS = ["-", " ", ".", "_", ""];
  const CASES = ["lower", "title", "upper", "mixed"];
  let words = null;

  // a whole number from 0 to n-1, every one as likely as the others
  function below(n) {
    const limit = Math.floor(0x100000000 / n) * n;
    const buf = new Uint32Array(1);
    for (;;) {
      crypto.getRandomValues(buf);
      if (buf[0] < limit) return buf[0] % n;
    }
  }
  const pick = (s) => s[below(s.length)];
  function shuffle(a) {
    for (let i = a.length - 1; i > 0; i--) {
      const j = below(i + 1);
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }

  // the choices, made safe: as the app does it
  function clean(raw) {
    const o = Object.assign({}, DEFAULTS);
    raw = raw && typeof raw === "object" ? raw : {};
    for (const [key, lo, hi] of [["length", 1, 128], ["words", 1, 40]]) {
      const n = Math.round(Number(raw[key]));
      if (Number.isFinite(n)) o[key] = Math.max(lo, Math.min(hi, n));
    }
    for (const key of ["upper", "lower", "digits", "symbols", "extended"]) {
      if (key in raw) o[key] = !!raw[key];
    }
    if (raw.kind === "password" || raw.kind === "passphrase") o.kind = raw.kind;
    if (SEPS.includes(raw.sep)) o.sep = raw.sep;
    if (CASES.includes(raw.case)) o.case = raw.case;
    if (!SETS.some(([k]) => o[k])) o.lower = true;
    return o;
  }

  async function load() {
    if (!words) {
      const text = await (await fetch("eff_large_wordlist.txt")).text();
      words = text.split(/\r?\n/).map((w) => w.trim()).filter(Boolean);
    }
    return words;
  }

  function password(o) {
    const sets = SETS.filter(([k]) => o[k]).map(([, chars]) => chars);
    const pool = sets.join("");
    const out = o.length >= sets.length ? sets.map(pick) : [];   // one of each kind, when it's long enough
    while (out.length < o.length) out.push(pick(pool));
    return shuffle(out).join("");
  }

  function passphrase(o) {
    let ws = Array.from({ length: o.words }, () => pick(words));
    if (o.case === "title") ws = ws.map((w) => w[0].toUpperCase() + w.slice(1));
    else if (o.case === "upper") ws = ws.map((w) => w.toUpperCase());
    else if (o.case === "mixed") ws = ws.map((w) => [...w].map((c) => (below(2) ? c.toUpperCase() : c)).join(""));
    return ws.join(o.sep);
  }

  // about how strong it is, in bits
  function bits(o) {
    if (o.kind === "passphrase") {
      let b = o.words * Math.log2(words.length);
      if (o.case === "mixed") {
        const letters = words.reduce((n, w) => n + w.replace(/-/g, "").length, 0) / words.length;
        b += o.words * letters;
      }
      return Math.round(b);
    }
    const pool = SETS.filter(([k]) => o[k]).reduce((n, [, chars]) => n + chars.length, 0);
    return Math.round(o.length * Math.log2(pool));
  }

  async function make(raw) {
    const o = clean(raw);
    if (o.kind === "passphrase") await load();
    else if (!words) load().catch(() => {});      // (ready for a switch to passphrases)
    return { password: o.kind === "passphrase" ? passphrase(o) : password(o), options: o, bits: bits(o) };
  }

  return { make, clean, DEFAULTS, SETS };
})();
