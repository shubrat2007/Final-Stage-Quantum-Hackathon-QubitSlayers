/* UI logic for the Quantum Communication Simulator web page (SIMULATION ONLY). */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const Q = window.QCS;
  const SAMPLE = {"description": "Example of the Member 1 -> Member 3 hand-over format (64 qubits, ideal channel, 0=Z/1=X).", "eve_fraction": 0.0, "noise": 0.0, "alice_bits": "1001000010111110110001110111011110000000110001100010000100101011", "alice_bases": "1111000111100100010000010010011001110100001010011110100111101000", "bob_bases": "0101000011100110011111110001000010010000001110110111010001011101", "bob_bits": "0011000110111100110001110110011111100000110101101011100010001111"};
  const SAMPLE_NAME = "sample_member1_output.json";
  const COLORS = { bg: "#0d1117", grid: "#30363d", text: "#8b949e", teal: "#2dd4bf", amber: "#f0b429", red: "#f85149" };

  let live = null;            // { params, res }
  let imported = null, importErr = null;
  let ctx = { res: null, alice: null, bob: null, error: null };
  let secToken = 0;
  let lastSweep = null;

  // ---------------------------------------------------------- helpers
  const pct = (x) => (Number.isNaN(x) ? "n/a" : (x * 100).toFixed(2) + "%");
  const bitsStr = (arr, lim) => { const s = Array.from(arr).join(""); return s.length <= (lim || 96) ? s : s.slice(0, lim || 96) + "... (" + s.length + " bits)"; };
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  function banner(kind, html) { const d = el("div", "banner " + kind); d.innerHTML = html; return d; }
  function download(name, text, mime) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: mime }));
    a.download = name; document.body.appendChild(a); a.click(); a.remove();
  }

  // -------------------------------------------------------- flow svg
  (function drawFlow() {
    const steps = [
      ["1 Alice", "prepares", "random bit +|random basis", "#1b8a8f", "#fff"],
      ["2 Channel /", "Eve (optional)", "intercept-resend|+ noise", "#c0392b", "#fff"],
      ["3 Bob", "measures", "random basis →|measurement", "#1b8a8f", "#fff"],
      ["4 Basis", "comparison", "bases announced|(not the bits)", "#1f3a5f", "#fff"],
      ["5 Sifting", "", "keep matching|bases (~50 %)", "#1f3a5f", "#fff"],
      ["6 QBER", "check", "disclose sample;|abort if > 11 %", "#e0a030", "#111"],
      ["7 Shared key", "use", "HKDF → AES-GCM|or one-time pad", "#2e8b57", "#fff"],
    ];
    const g = $("boxes"); const NS = "http://www.w3.org/2000/svg";
    const mk = (n, a) => { const e = document.createElementNS(NS, n); Object.keys(a).forEach((k) => e.setAttribute(k, a[k])); return e; };
    steps.forEach((s, i) => {
      const x = 5 + i * 143;
      g.appendChild(mk("rect", { x, y: 25, width: 120, height: 70, rx: 10, fill: s[3], stroke: "#30363d" }));
      [[s[0], 52], [s[1], 72]].forEach(([t, y]) => { if (!t) return; const tx = mk("text", { x: x + 60, y, fill: s[4], "font-size": 13, "font-weight": 700 }); tx.textContent = t; g.appendChild(tx); });
      s[2].split("|").forEach((t, k) => { const tx = mk("text", { x: x + 60, y: 118 + k * 16, fill: "#8b949e", "font-size": 11.5 }); tx.textContent = t; g.appendChild(tx); });
      if (i < 6) g.appendChild(mk("line", { x1: x + 122, y1: 60, x2: x + 141, y2: 60, stroke: "#8b949e", "stroke-width": 2, "marker-end": "url(#ah)" }));
    });
    const note = mk("text", { x: 500, y: 178, fill: "#8b949e", "font-size": 11, "font-style": "italic" });
    note.textContent = "Quantum channel carries step 2 · classical authenticated channel carries steps 4-6 · step 7 feeds the secure-message demo";
    g.appendChild(note);
  })();

  // ------------------------------------------------------------ tabs
  $("tabs").addEventListener("click", (e) => {
    const t = e.target.dataset && e.target.dataset.tab; if (!t) return;
    document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("active", b === e.target));
    document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === "tab-" + t));
    if (t === "study" && lastSweep) drawSweep();
  });

  // --------------------------------------------------------- context
  function computeCtx() {
    const src = $("src").value;
    ctx = { res: null, alice: null, bob: null, error: null };
    if (src === "live") ctx.res = live && live.res;
    else if (src === "import") { if (importErr) ctx.error = importErr; else ctx.res = imported; }
    else {
      const m = $("pasteMsg");
      try { const k = Q.parseBits($("pasteKey").value); ctx.alice = k; ctx.bob = k.slice();
        m.className = "banner ok"; m.textContent = k.length + " bits accepted"; }
      catch (e) { ctx.error = e.message; m.className = "banner bad"; m.textContent = e.message; }
    }
    if (ctx.res) { ctx.alice = ctx.res.aliceFinal; ctx.bob = ctx.res.bobFinal; }
  }

  function renderAll() { computeCtx(); renderRun(); renderSecure(); renderExport(); }

  // ----------------------------------------------------------- source
  function setSource() {
    const s = $("src").value;
    ["live", "import", "paste"].forEach((k) => $("box-" + k).classList.toggle("hide", k !== s));
    renderAll();
  }
  $("src").addEventListener("change", setSource);

  const sliders = [["n", "v-n", (v) => v], ["eve", "v-eve", (v) => (+v).toFixed(2)], ["noise", "v-noise", (v) => (+v).toFixed(3)],
    ["frac", "v-frac", (v) => (+v).toFixed(2)], ["ifrac", "v-ifrac", (v) => (+v).toFixed(2)], ["trials", "v-trials", (v) => v]];
  sliders.forEach(([id, lab, f]) => $(id).addEventListener("input", () => { $(lab).textContent = f($(id).value); if (id === "ifrac") reImport(); else markChanged(); }));
  ["seed"].forEach((id) => $(id).addEventListener("input", markChanged));

  function liveParams() { return { n: +$("n").value, eve: +$("eve").value, noise: +$("noise").value, frac: +$("frac").value, seed: Math.max(0, parseInt($("seed").value || "0", 10)) }; }
  function markChanged() { if (!live) return; $("changed").classList.toggle("hide", JSON.stringify(live.params) === JSON.stringify(liveParams())); }
  function runLive() {
    const p = liveParams();
    live = { params: p, res: Q.simulate(p.n, p.eve, p.noise, p.frac, p.seed) };
    $("changed").classList.add("hide"); renderAll();
  }
  $("run").addEventListener("click", runLive);

  // import
  let importRaw = null;
  function reImport() {
    if (!importRaw) return;
    try { imported = Q.loadFile(importRaw.name, importRaw.text, +$("ifrac").value, 0); importErr = null;
      const m = $("importMsg"); m.className = "banner ok"; m.textContent = "Loaded " + importRaw.name + ": " + imported.n + " qubits"; }
    catch (e) { imported = null; importErr = e.message; const m = $("importMsg"); m.className = "banner bad"; m.textContent = e.message; }
    renderAll();
  }
  $("file").addEventListener("change", (e) => {
    const f = e.target.files[0]; if (!f) return;
    const r = new FileReader(); r.onload = () => { importRaw = { name: f.name, text: String(r.result) }; reImport(); }; r.readAsText(f);
  });
  $("useSample").addEventListener("click", () => { importRaw = { name: SAMPLE_NAME, text: JSON.stringify(SAMPLE) }; reImport(); });
  $("pasteKey").addEventListener("input", renderAll);

  // ----------------------------------------------------------- tab 2
  function renderRun() {
    const body = $("runBody"); body.innerHTML = "";
    const res = ctx.res;
    if (ctx.error && !res) { body.appendChild(banner("bad", ctx.error)); return; }
    if (!res) { body.appendChild(banner("info", "This tab needs a BB84 run (live or imported). Pick <b>Live BB84 simulation</b> and press Run.")); return; }
    const par = Object.assign({}, res.params); delete par.source;
    body.appendChild(el("p", "muted", "Source: " + res.params.source + " | parameters: " + JSON.stringify(par)));
    const M = el("div", "metrics");
    [["Transmitted", res.n], ["Sifted", res.sifted.length + " (" + Math.round(100 * res.sifted.length / res.n) + "%)"],
     ["QBER sample size", res.sample.length], ["QBER (disclosed sample)", pct(res.qberSample)],
     ["QBER (all sifted, sim-only)", pct(res.qberFull)], ["Final key bits", res.final.length]]
      .forEach(([l, v]) => { const m = el("div", "metric"); m.appendChild(el("small", "", l)); m.appendChild(el("strong", "", String(v))); M.appendChild(m); });
    body.appendChild(M);
    body.appendChild(res.secure
      ? banner("ok", "✅ QBER " + pct(res.qberSample) + " ≤ 11% threshold → key <b>ACCEPTED</b> (residual Alice/Bob mismatches: " + res.residual + "; error correction would remove them).")
      : banner("bad", "🚨 QBER " + pct(res.qberSample) + " &gt; 11% threshold → possible eavesdropping or excessive noise. Protocol <b>ABORTS</b> and the key is discarded."));
    if ("eve_fraction" in res.params && "noise" in res.params)
      body.appendChild(el("p", "muted", "Theory for these settings: expected QBER ≈ " + pct(Q.expectedQBER(res.params.eve_fraction, res.params.noise)) + ". Single runs scatter around it - see tab 3 for repeated runs."));

    body.appendChild(el("h3", "", "Qubit-by-qubit view"));
    const rows = el("input"); rows.type = "range"; rows.min = 8; rows.max = Math.min(res.n, 200); rows.value = Math.min(24, res.n);
    const rl = el("label", "", "Rows to display: "); const rb = el("b", "", rows.value); rl.appendChild(rb);
    body.appendChild(rl); body.appendChild(rows);
    const tw = el("div", "tablewrap"); body.appendChild(tw);
    const draw = () => { rb.textContent = rows.value; tw.innerHTML = ""; tw.appendChild(buildTable(res, +rows.value)); };
    rows.addEventListener("input", draw); draw();

    body.appendChild(el("h3", "", "Bit funnel"));
    [["Transmitted", res.n], ["After sifting", res.sifted.length], ["Final key (after QBER sample)", res.final.length]].forEach(([l, v]) => {
      const b = el("div", "bar"); b.appendChild(el("span", "lbl", l));
      const f = el("span", "fill"); f.style.width = Math.max(1, 55 * v / res.n) + "%"; b.appendChild(f); b.appendChild(el("span", "", String(v))); body.appendChild(b);
    });
    body.appendChild(el("h3", "", "Keys"));
    body.appendChild(el("pre", "", "Alice: " + bitsStr(res.aliceFinal) + "\nBob  : " + bitsStr(res.bobFinal)));
  }

  function buildTable(res, limit) {
    const t = el("table"); const hasEve = !!res.eveHit;
    const cols = ["#", "Alice bit", "Alice basis", "Qubit sent"].concat(hasEve ? ["Eve"] : [], ["Bob basis", "Bob result", "Bases match", "Role", "Mismatch"]);
    const thead = el("thead"); const hr = el("tr"); cols.forEach((c) => hr.appendChild(el("th", "", c))); thead.appendChild(hr); t.appendChild(thead);
    const sample = new Set(res.sample); const tb = el("tbody");
    for (let i = 0; i < Math.min(limit, res.n); i++) {
      const tr = el("tr"); const add = (v, c) => tr.appendChild(el("td", c || "", String(v)));
      add(i); add(res.aliceBits[i]); add(Q.BASIS[res.aliceBases[i]]); add(Q.STATE[res.aliceBases[i] + "," + res.aliceBits[i]]);
      if (hasEve) add(res.eveHit[i] ? Q.BASIS[res.eveBases[i]] + "->" + res.eveBits[i] : "-", res.eveHit[i] ? "e" : "d");
      add(Q.BASIS[res.bobBases[i]]); add(res.bobBits[i]);
      const m = res.siftMask[i];
      add(m ? "yes" : "no", m ? "" : "d");
      add(m ? (sample.has(i) ? "QBER sample (disclosed)" : "KEY") : "discarded", m ? (sample.has(i) ? "s" : "k") : "d");
      const err = m && res.aliceBits[i] !== res.bobBits[i];
      add(m ? (err ? "ERROR" : "ok") : "", err ? "e" : "");
      tb.appendChild(tr);
    }
    t.appendChild(tb); return t;
  }

  // ----------------------------------------------------------- tab 3
  $("runSweep").addEventListener("click", () => {
    const btn = $("runSweep"); btn.disabled = true; btn.textContent = "Running...";
    setTimeout(() => {
      const kind = $("sweepKind").value, n = +$("sweepN").value, trials = +$("trials").value;
      const xs = Array.from({ length: 9 }, (_, i) => (kind === "noise" ? 0.2 : 1.0) * i / 8);
      const r = Q.qberSweep(kind, xs, n, trials);
      lastSweep = { kind, xs, mean: r.means, sd: r.stds, trials,
        theory: xs.map((x) => (kind === "noise" ? Q.expectedQBER(0, x) : Q.expectedQBER(x, 0))),
        xl: kind === "noise" ? "Channel noise (bit-flip probability)" : "Eve intercept fraction" };
      btn.disabled = false; btn.textContent = "Run sweep"; drawSweep();
    }, 30);
  });
  function drawSweep() {
    const S = lastSweep, body = $("sweepBody"); body.innerHTML = "";
    const cv = el("canvas"); body.appendChild(cv); drawChart(cv, S);
    const tw = el("div", "tablewrap"); tw.style.marginTop = "10px"; const t = el("table");
    const hr = el("tr"); [S.xl, "mean QBER", "std", "theory"].forEach((h) => hr.appendChild(el("th", "", h)));
    const th = el("thead"); th.appendChild(hr); t.appendChild(th); const tb = el("tbody");
    S.xs.forEach((x, i) => { const tr = el("tr"); [x.toFixed(3), pct(S.mean[i]), pct(S.sd[i]), pct(S.theory[i])].forEach((v) => tr.appendChild(el("td", "", v))); tb.appendChild(tr); });
    t.appendChild(tb); tw.appendChild(t); body.appendChild(tw);
    body.appendChild(banner("info", "Interpretation: noise <i>p</i> gives QBER ≈ <i>p</i>; full intercept-resend gives ≈ 25 %. QBER alone cannot say <i>who</i> caused the errors - any disturbance is conservatively attributed to Eve."));
  }
  function drawChart(cv, S) {
    const dpr = window.devicePixelRatio || 1, W = cv.clientWidth || 640, H = 320;
    cv.width = W * dpr; cv.height = H * dpr; const c = cv.getContext("2d"); if (!c) return;
    c.scale(dpr, dpr); c.fillStyle = COLORS.bg; c.fillRect(0, 0, W, H);
    const L = 56, R = 16, T = 18, B = 46, pw = W - L - R, ph = H - T - B;
    const ymax = Math.max(0.13, ...S.mean.map((m, i) => m + S.sd[i]), ...S.theory) * 1.1;
    const xmax = S.xs[S.xs.length - 1];
    const X = (x) => L + (x / xmax) * pw, Y = (y) => T + ph - (y / ymax) * ph;
    c.font = "12px system-ui,sans-serif"; c.strokeStyle = COLORS.grid; c.fillStyle = COLORS.text; c.lineWidth = 1;
    for (let i = 0; i <= 5; i++) { const y = ymax * i / 5; c.beginPath(); c.moveTo(L, Y(y)); c.lineTo(L + pw, Y(y)); c.stroke(); c.textAlign = "right"; c.fillText((y * 100).toFixed(0) + "%", L - 6, Y(y) + 4); }
    c.textAlign = "center"; S.xs.forEach((x) => c.fillText(x.toFixed(S.kind === "noise" ? 3 : 2), X(x), T + ph + 16));
    c.fillText(S.xl, L + pw / 2, H - 8);
    c.save(); c.translate(14, T + ph / 2); c.rotate(-Math.PI / 2); c.fillText("QBER", 0, 0); c.restore();
    c.setLineDash([6, 4]); c.strokeStyle = COLORS.red; c.beginPath(); c.moveTo(L, Y(0.11)); c.lineTo(L + pw, Y(0.11)); c.stroke(); c.setLineDash([]);
    c.fillStyle = COLORS.red; c.textAlign = "left"; c.fillText("11% abort threshold", L + 6, Y(0.11) - 5);
    c.strokeStyle = COLORS.teal; c.lineWidth = 2; c.beginPath(); S.xs.forEach((x, i) => (i ? c.lineTo(X(x), Y(S.theory[i])) : c.moveTo(X(x), Y(S.theory[i])))); c.stroke();
    c.lineWidth = 1.5; c.strokeStyle = COLORS.amber; c.fillStyle = COLORS.amber;
    S.xs.forEach((x, i) => { c.beginPath(); c.moveTo(X(x), Y(S.mean[i] - S.sd[i])); c.lineTo(X(x), Y(S.mean[i] + S.sd[i])); c.stroke();
      c.beginPath(); c.arc(X(x), Y(S.mean[i]), 4, 0, 6.2832); c.fill(); });
    c.textAlign = "left"; c.fillStyle = COLORS.teal; c.fillText("— theory", L + pw - 190, T + 12);
    c.fillStyle = COLORS.amber; c.fillText("● simulated mean ± sd (" + S.trials + " runs)", L + pw - 120 - 70, T + 28);
  }
  window.addEventListener("resize", () => { if (lastSweep && document.getElementById("tab-study").classList.contains("active")) drawSweep(); });

  // ----------------------------------------------------------- tab 4
  ["recon", "tamper", "override", "msg"].forEach((id) => $(id).addEventListener("input", renderSecure));
  document.querySelectorAll("input[name=cipher]").forEach((r) => r.addEventListener("change", renderSecure));

  async function renderSecure() {
    const tok = ++secToken; const notice = $("secNotice"); notice.innerHTML = "";
    const main = $("secMain"), ovr = $("overrideRow");
    if (!ctx.alice) { main.classList.add("hide"); ovr.classList.add("hide");
      notice.appendChild(banner("warn", ctx.error || "No key available yet - generate or import one in the sidebar.")); return; }
    const res = ctx.res;
    if (res && !res.secure) {
      notice.appendChild(banner("bad", "QBER " + pct(res.qberSample) + " is above 11%: a real system would discard this key."));
      ovr.classList.remove("hide");
      if (!$("override").checked) { main.classList.add("hide"); return; }
    } else { ovr.classList.add("hide"); }
    main.classList.remove("hide");
    const ak = ctx.alice; let bk = ctx.bob;
    const mism = ak.reduce((s, b, i) => s + (b !== bk[i] ? 1 : 0), 0);
    const M = $("secMetrics"); M.innerHTML = "";
    [["Alice key bits", ak.length], ["Bob key bits", bk.length], ["Key mismatches", mism]].forEach(([l, v]) => {
      const m = el("div", "metric"); m.appendChild(el("small", "", l)); m.appendChild(el("strong", "", String(v))); M.appendChild(m); });
    $("reconRow").classList.toggle("hide", mism === 0);
    if (mism && $("recon").checked) bk = ak.slice();
    const aes = document.querySelector("input[name=cipher]:checked").value === "aes";
    $("tamperRow").classList.toggle("hide", !aes);
    const A = $("aliceOut"), B = $("bobOut"); A.innerHTML = ""; B.innerHTML = "";
    const data = new TextEncoder().encode($("msg").value);
    if (!data.length) { A.appendChild(banner("info", "Type a message to encrypt.")); return; }
    try {
      const pkt = aes ? await Q.aesEncrypt(data, ak) : Q.otpEncrypt(data, ak);
      const wire = aes && $("tamper").checked ? Q.tamper(pkt, 3) : pkt;
      let out = null, err = null;
      try { out = aes ? await Q.aesDecrypt(wire, bk) : Q.otpDecrypt(wire, bk); } catch (e) { err = e; }
      if (tok !== secToken) return;
      A.appendChild(el("p", "muted", aes ? "Key = HKDF-SHA256(first " + ak.length + " agreed bits, public salt) → 256-bit AES key" : "Uses " + data.length * 8 + " of the " + ak.length + " agreed bits directly (never reuse them!)"));
      if (aes) A.appendChild(el("pre", "", "salt  : " + Q.hex(pkt.salt) + "\nnonce : " + Q.hex(pkt.nonce)));
      A.appendChild(el("label", "", "Ciphertext (hex, on the public channel)")); A.appendChild(el("pre", "", Q.hex(wire.ciphertext)));
      if (err) B.appendChild(banner("bad", "❌ Decryption refused: " + err.message));
      else {
        const same = out.length === data.length && out.every((v, i) => v === data[i]);
        B.appendChild(same ? banner("ok", "Decryption successful - plaintext recovered.") : banner("warn", "Decrypted bytes differ from the original (" + Q.bitErrors(out, data) + " bit errors)."));
        B.appendChild(el("label", "", "Bob's plaintext")); B.appendChild(el("pre", "", new TextDecoder().decode(out)));
      }
    } catch (e) {
      if (tok !== secToken) return;
      A.appendChild(banner("warn", e.message + (aes ? " → Increase the number of qubits (final key ≈ 37% of transmitted)." : " → Shorten the message or increase the number of qubits (final key ≈ 37% of transmitted).")));
    }
  }

  // ----------------------------------------------------------- tab 5
  function buildLog() {
    const ts = new Date().toLocaleTimeString(), res = ctx.res, L = [];
    if (!res) { return ctx.alice ? ["[" + ts + "] Key source: manually supplied agreed key (" + ctx.alice.length + " bits). No BB84 run."] : ["[" + ts + "] No key loaded."]; }
    const p = res.params;
    L.push("[" + ts + "] Key source: " + p.source, "[" + ts + "] Alice prepared " + res.n + " qubits (random bit + random basis).");
    if (res.eveHit) L.push("[" + ts + "] Eve intercepted " + res.eveHit.reduce((s, v) => s + v, 0) + " qubits (setting " + p.eve_fraction + "); channel noise setting " + p.noise + ".");
    L.push("[" + ts + "] Bob measured " + res.n + " qubits in random bases.",
      "[" + ts + "] Bases compared publicly: " + res.sifted.length + " matched (" + pct(res.sifted.length / res.n) + "), " + (res.n - res.sifted.length) + " discarded.",
      "[" + ts + "] " + res.sample.length + " sifted bits disclosed for QBER -> " + pct(res.qberSample) + " (all-sifted QBER, simulation-only: " + pct(res.qberFull) + ").",
      "[" + ts + "] Decision at 11% threshold: " + (res.secure ? "ACCEPT" : "ABORT") + ".",
      "[" + ts + "] Final key: " + res.final.length + " bits; Alice/Bob mismatches: " + res.residual + ".");
    return L;
  }
  function renderExport() { $("logBox").textContent = buildLog().join("\n"); }
  $("dlJson").addEventListener("click", () => {
    const res = ctx.res, rec = { exported_at: new Date().toISOString(), label: "SIMULATION - not a hardware experiment", log: buildLog() };
    if (res) rec.session = { params: res.params, n_transmitted: res.n, alice_bits: Array.from(res.aliceBits), alice_bases: Array.from(res.aliceBases),
      bob_bases: Array.from(res.bobBases), bob_bits: Array.from(res.bobBits), eve_intercepted: res.eveHit ? Array.from(res.eveHit) : null,
      sifted_length: res.sifted.length, sample_size: res.sample.length, qber_sample: res.qberSample, qber_full: res.qberFull,
      final_key_length: res.final.length, alice_final_key: res.aliceFinal.join(""), bob_final_key: res.bobFinal.join(""),
      secure_under_threshold: res.secure, qber_threshold: Q.QBER_THRESHOLD };
    else if (ctx.alice) rec.session = { manual_key_bits: ctx.alice.join("") };
    download("session_record.json", JSON.stringify(rec, null, 2), "application/json");
  });
  $("dlCsv").addEventListener("click", () => {
    const r = ctx.res; if (!r) { alert("Run or import a BB84 session first."); return; }
    const smp = new Set(r.sample); const L = ["index,alice_bit,alice_basis,bob_basis,bob_bit,sifted,in_qber_sample" + (r.eveHit ? ",eve_intercepted" : "")];
    for (let i = 0; i < r.n; i++) L.push([i, r.aliceBits[i], r.aliceBases[i], r.bobBases[i], r.bobBits[i], r.siftMask[i], smp.has(i) ? 1 : 0].concat(r.eveHit ? [r.eveHit[i]] : []).join(","));
    download("bb84_raw_results.csv", L.join("\n"), "text/csv");
  });

  // ------------------------------------------------------------- init
  $("envBox").appendChild(el("p", "muted", "Browser: " + navigator.userAgent.split(") ")[0].split("(").pop() + " · WebCrypto available: " + (!!(window.crypto && window.crypto.subtle))));
  $("pasteKey").value = "10110010".repeat(30);
  if (!(window.crypto && window.crypto.subtle)) {
    $("secNotice").appendChild(banner("warn", "WebCrypto is unavailable (page must be served over HTTPS or localhost). The encryption demo is disabled."));
  }
  runLive(); setSource();
})();
