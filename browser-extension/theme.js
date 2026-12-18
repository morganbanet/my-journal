// The look of My Journal's pop-up boxes, in whichever theme the journal is wearing:
// Classic: a cream card with a fine double border, held by a gold paper clip.
// Rustic:  a torn scrap of parchment, pinned by a brass tack.
// Café:    a stitched card stuck down with washi tape.
// Modern:  a flat dark card with rounded corners, in a clean app font.
// The app sends the colours (theme) with each answer; until then, Classic's.
(() => {
  const CLASSIC = {
    kind: "classic", paper: "#f6ebcd", top: "#fff6d7", bottom: "#e9dfc2", border: "#aca48f", light: "#fffcf4",
    dark: "#f0e2c3", edge: "#ead9b8", line: "#c9bb9a", ink: "#25306a", pencil: "#8c8270", red: "#a8323a",
    red_hot: "#932c33", red_edge: "#752328", paper_light: "#fffcf4", on: "#7d9f72", select: "#f6e2a6",
    brass_hi: "#ffffa9", brass: "#d3ac6f", brass_lo: "#78623f", brass_edge: "#645235", clip_dark: "#8c724a",
    clip_light: "#fbcd84", tape: "#a7bccf", tape_line: "#59728c", dots: true, head: "Segoe Script", head_bold: false,
  };

  function rgba(hex, a) {
    const h = String(hex || "#000000").replace("#", "");
    const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
    return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
  }

  // a torn edge, the same every time (it's a seeded wobble, like the app's)
  function tornEdge() {
    let seed = 7;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const pts = [];
    const side = (n, f) => { for (let i = 0; i <= n; i++) pts.push(f(i / n, (rnd() * 3.2).toFixed(1))); };
    side(18, (t, j) => `${(t * 100).toFixed(1)}% ${j}px`);
    side(10, (t, j) => `calc(100% - ${j}px) ${(t * 100).toFixed(1)}%`);
    side(18, (t, j) => `${(100 - t * 100).toFixed(1)}% calc(100% - ${j}px)`);
    side(10, (t, j) => `${j}px ${(100 - t * 100).toFixed(1)}%`);
    return `polygon(${pts.join(", ")})`;
  }

  function css(th) {
    const T = Object.assign({}, CLASSIC, th || {});
    const cafe = T.kind === "cafe", rustic = T.kind === "rustic", modern = T.kind === "modern";
    const r = cafe || modern ? "8px" : "4px";
    const hand = modern ? `"Segoe UI Variable Text", "Segoe UI", "Noto Sans", Ubuntu, Cantarell, sans-serif`
                        : `"Ink Free", "Segoe Print", "Comic Sans MS", cursive`;
    return `
      .mj { color: ${rgba(T.ink, .86)}; font: ${modern ? "14px/1.5" : "17px/1.4"} ${hand};
        -webkit-font-smoothing: antialiased; box-sizing: border-box; text-align: left; }
      .mj *, .mj *::before, .mj *::after { box-sizing: border-box; }
      .mj .paper { position: relative; padding: 26px 28px 20px; }
      .mj .title { font-family: "${T.head}", ${modern ? hand : `"Segoe Script", cursive`}; font-weight: ${T.head_bold ? (modern ? 600 : 700) : 400};
        font-size: ${modern ? 18 : cafe ? 21 : 23}px; line-height: 1.25; color: ${T.ink}; margin: 0 26px 10px 0; }
      .mj .text { margin: 0 0 14px; }
      .mj .small { font-size: 14px; color: ${T.pencil}; }
      .mj button { font: inherit; color: inherit; }
      .mj .btn { font-size: 16px; line-height: 1.2; padding: 5px 16px; border-radius: ${r}; cursor: pointer;
        background: transparent; color: ${T.ink}; border: 1.2px solid ${rgba(T.ink, .35)}; }
      .mj .btn:hover, .mj .btn:focus-visible { background: ${rgba(T.ink, .09)}; border-color: ${rgba(T.ink, .6)}; outline: none; }
      .mj .btn.main { background: ${T.red}; border-color: ${T.red_edge}; color: ${modern ? "#1b1408" : T.paper_light}; }
      .mj .btn.main:hover, .mj .btn.main:focus-visible { background: ${T.red_hot}; }
      .mj .row { display: flex; justify-content: flex-end; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 6px; }
      .mj .login { display: block; width: 100%; text-align: left; margin: 0 0 8px; padding: 6px 14px; cursor: pointer;
        border-radius: ${r}; border: 1.2px solid ${rgba(T.ink, .3)}; background: transparent; color: ${T.ink}; }
      .mj .login:hover, .mj .login:focus-visible { background: ${rgba(T.select, .7)}; border-color: ${rgba(T.ink, .55)}; outline: none; }
      .mj .login small { display: block; font-size: 14px; color: ${T.pencil}; }
      .mj .link { background: none; border: 0; padding: 0; cursor: pointer; color: ${T.red}; font-size: 16px; }
      .mj .link:hover { color: ${T.red_hot}; text-decoration: underline; }
      .mj .x { position: absolute; top: 14px; right: 16px; background: none; border: 0; cursor: pointer; padding: 2px 6px;
        font: 22px/1 Georgia, serif; color: ${rgba(T.ink, .5)}; z-index: 2; }
      .mj .x:hover { color: ${T.ink}; }
      .mj input.search { width: 100%; font: inherit; font-size: 16px; color: ${T.ink}; background: transparent;
        border: 0; border-bottom: 1.2px solid ${rgba(T.ink, .3)}; padding: 3px 2px; margin: 0 0 10px; outline: none; }
      .mj input.search:focus { border-bottom-color: ${rgba(T.ink, .65)}; }
      .mj input.search::placeholder { color: ${rgba(T.pencil, .8)}; }
      .mj .switch { display: flex; align-items: center; gap: 12px; cursor: pointer; background: none; border: 0;
        padding: 0; width: 100%; text-align: left; color: ${T.ink}; font-size: 16px; }
      .mj .knob { flex: none; width: 38px; height: 20px; border-radius: 10px; position: relative; transition: background .18s;
        border: 1.3px solid ${rgba(T.ink, .65)}; background: ${T.paper}; }
      .mj .knob::after { content: ""; position: absolute; top: 2px; left: 2px; width: 14px; height: 14px; border-radius: 50%;
        background: ${T.paper_light}; border: 1px solid ${rgba(T.ink, .5)}; transition: left .18s; }
      .mj .switch.on .knob { background: ${T.on}; }
      .mj .switch.on .knob::after { left: 19px; }

      /* the paper itself */
      .mj.classic .paper { background: linear-gradient(${T.top}, ${T.bottom}); border-radius: 2px; }
      .mj.classic .paper::before, .mj.classic .paper::after { content: ""; position: absolute; pointer-events: none; }
      .mj.classic .paper::before { inset: 4.5px; border: 1px solid ${rgba(T.border, .6)}; }
      .mj.classic .paper::after { inset: 7.5px; border: .8px solid ${rgba(T.border, .36)}; }
      .mj.rustic .paper { background: radial-gradient(ellipse 80% 85% at 50% 42%, ${T.light} 0%, ${T.paper} 65%, ${T.dark} 100%);
        box-shadow: inset 0 0 22px 6px ${rgba(T.edge, .85)}, inset 0 0 0 600px ${rgba(T.dark, .1)}; }
      .mj.cafe .paper { background: linear-gradient(${T.top}, ${T.bottom}); border-radius: 4px; }
      .mj.modern .paper { background: ${T.paper}; border-radius: 14px; border: 1px solid ${T.edge || "#2f2c28"}; }
      .mj.cafe .paper::before { content: ""; position: absolute; inset: 6px; border: 1.1px dashed ${rgba(T.border, .6)};
        border-radius: 3px; pointer-events: none; }

      /* the card on a web page: a toast at the top right, sliding in from the edge (and back out) */
      .card { position: fixed; top: 24px; right: 20px; width: 370px; max-width: calc(100vw - 40px); z-index: 2147483647;
        animation: mj-in .34s cubic-bezier(.2, .85, .25, 1); transition: transform .26s ease-in, opacity .26s ease-in; }
      .card.now { animation: none; }
      .card.out { transform: translateX(calc(100% + 40px)); opacity: 0; }
      @keyframes mj-in { from { opacity: 0; transform: translateX(calc(100% + 40px)); } }
      @media (prefers-reduced-motion: reduce) { .card { animation: none; transition: none; } }
      .card.classic .paper, .card.cafe .paper, .card.modern .paper { box-shadow: 0 10px 28px rgba(0, 0, 0, .3), 0 2px 6px rgba(0, 0, 0, .18); }
      .card.rustic { filter: drop-shadow(0 8px 14px rgba(0, 0, 0, .35)); }
      .card.rustic .paper { clip-path: ${tornEdge()}; padding-top: 30px; }

      .clip { position: absolute; left: 46px; top: -12px; width: 16px; height: 44px; transform: rotate(-6deg); z-index: 3;
        pointer-events: none; overflow: visible; }
      .tack { position: absolute; left: 50%; top: -5px; width: 15px; height: 15px; margin-left: -7.5px; border-radius: 50%; z-index: 3;
        background: radial-gradient(circle at 34% 32%, ${T.brass_hi} 0%, ${T.brass} 50%, ${T.brass_lo} 100%);
        border: .8px solid ${T.brass_edge}; box-shadow: 2px 3px 3px rgba(0, 0, 0, .3); pointer-events: none; }
      .tape { position: absolute; top: -6px; width: 58px; height: 18px; z-index: 3; pointer-events: none; opacity: .82;
        background-color: ${T.tape};
        background-image: ${T.dots ? `radial-gradient(circle, rgba(255,255,255,.65) 1.8px, transparent 2.2px)`
                                   : `repeating-linear-gradient(60deg, ${rgba(T.tape_line, .45)} 0 4px, transparent 4px 10px)`};
        background-size: ${T.dots ? "8px 8px" : "auto"};
        clip-path: polygon(0 0, 100% 0, 96% 20%, 100% 40%, 96% 60%, 100% 80%, 96% 100%, 0 100%, 4% 80%, 0 60%, 4% 40%, 0 20%); }
      .tape.l { left: -12px; transform: rotate(-38deg); }
      .tape.r { right: -12px; transform: rotate(38deg); }
    `;
  }

  // the clip, tack or tape that holds the paper, as in the app
  function decorate(holder, th) {
    const T = Object.assign({}, CLASSIC, th || {});
    if (T.kind === "modern") {
      return;                                            // nothing holds it down: it's not paper
    } else if (T.kind === "rustic") {
      const t = document.createElement("div");
      t.className = "tack";
      holder.prepend(t);
    } else if (T.kind === "cafe") {
      for (const s of ["l", "r"]) {
        const t = document.createElement("div");
        t.className = `tape ${s}`;
        holder.prepend(t);
      }
    } else {
      const ns = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(ns, "svg");
      svg.setAttribute("class", "clip");
      svg.setAttribute("viewBox", "-2 -2 18 46");
      const d = "M5 12 L5 32 A3 3 0 0 0 11 32 L11 5 A5 5 0 0 0 1 5 L1 35 A6 6 0 0 0 13 35 L13 16";
      for (const [col, w, dx, dy] of [["rgba(0,0,0,.24)", 2.6, 1, 1.5], [T.clip_dark, 2.6, 0, 0], [T.clip_light, 1.3, 0, 0]]) {
        const path = document.createElementNS(ns, "path");
        path.setAttribute("d", d);
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", col);
        path.setAttribute("stroke-width", w);
        path.setAttribute("stroke-linecap", "round");
        path.setAttribute("stroke-linejoin", "round");
        if (dx || dy) path.setAttribute("transform", `translate(${dx} ${dy})`);
        svg.append(path);
      }
      holder.prepend(svg);
    }
  }

  globalThis.MyJournalTheme = { css, decorate, rgba, CLASSIC };
})();
