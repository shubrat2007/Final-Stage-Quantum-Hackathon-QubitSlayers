/* Quantum Communication Simulator - browser engine (SIMULATION ONLY).
   JavaScript port of qcs/bb84.py, qcs/importer.py and qcs/crypto.py.
   Basis 0 = Z, basis 1 = X. Crypto uses the browser's WebCrypto API (HKDF-SHA256 + AES-256-GCM). */
(function (root) {
  "use strict";
  const QBER_THRESHOLD = 0.11;
  const MIN_KEY_BITS = 128;
  const BASIS = ["Z", "X"];
  const STATE = { "0,0": "|0>", "0,1": "|1>", "1,0": "|+>", "1,1": "|->" };

  // ---------------------------------------------------------------- RNG
  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // ---------------------------------------------------------------- BB84
  function finalize(res, sampleFraction, seed) {
    const rnd = mulberry32((((seed | 0) + 1) >>> 0));
    const n = res.n;
    const sift = new Uint8Array(n);
    const sifted = [];
    for (let i = 0; i < n; i++) {
      sift[i] = res.aliceBases[i] === res.bobBases[i] ? 1 : 0;
      if (sift[i]) sifted.push(i);
    }
    let k = Math.round(sampleFraction * sifted.length);
    if (sampleFraction > 0 && sifted.length > 1) k = Math.min(Math.max(k, 1), sifted.length - 1);
    const pool = sifted.slice();
    for (let i = pool.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      const t = pool[i]; pool[i] = pool[j]; pool[j] = t;
    }
    const sample = pool.slice(0, k).sort((a, b) => a - b);
    const sset = new Set(sample);
    const fin = sifted.filter((i) => !sset.has(i));

    const mism = (idx) => idx.reduce((s, i) => s + (res.aliceBits[i] !== res.bobBits[i] ? 1 : 0), 0);
    res.siftMask = sift;
    res.sifted = sifted;
    res.sample = sample;
    res.final = fin;
    res.qberFull = sifted.length ? mism(sifted) / sifted.length : NaN;
    res.qberSample = sample.length ? mism(sample) / sample.length : NaN;
    res.aliceFinal = fin.map((i) => res.aliceBits[i]);
    res.bobFinal = fin.map((i) => res.bobBits[i]);
    res.residual = mism(fin);
    res.secure = !Number.isNaN(res.qberSample) && res.qberSample <= QBER_THRESHOLD;
    res.params.sample_fraction = sampleFraction;
    return res;
  }

  function simulate(n, eve, noise, sampleFraction, seed) {
    eve = eve || 0; noise = noise || 0;
    if (sampleFraction === undefined) sampleFraction = 0.25;
    if (seed === undefined) seed = 42;
    if (!(n >= 2)) throw new Error("n must be at least 2");
    if (!(eve >= 0 && eve <= 1 && noise >= 0 && noise <= 0.5))
      throw new Error("eve fraction must be in [0,1] and noise in [0,0.5]");
    const rnd = mulberry32(seed >>> 0);
    const bit = () => (rnd() < 0.5 ? 0 : 1);
    const aliceBits = new Uint8Array(n), aliceBases = new Uint8Array(n), bobBases = new Uint8Array(n);
    const bobBits = new Uint8Array(n), eveHit = new Uint8Array(n);
    const eveBases = new Int8Array(n), eveBits = new Int8Array(n);
    for (let i = 0; i < n; i++) {
      const a = bit(), ab = bit(), bb = bit();
      const hit = rnd() < eve ? 1 : 0;
      const eb = bit(), guess = bit();
      const ebit = eb === ab ? a : guess;
      const chBit = hit ? ebit : a;
      const chBasis = hit ? eb : ab;
      let b = bb === chBasis ? chBit : bit();
      if (rnd() < noise) b ^= 1;
      aliceBits[i] = a; aliceBases[i] = ab; bobBases[i] = bb; bobBits[i] = b;
      eveHit[i] = hit; eveBases[i] = hit ? eb : -1; eveBits[i] = hit ? ebit : -1;
    }
    const res = {
      n, aliceBits, aliceBases, bobBases, bobBits, eveHit, eveBases, eveBits,
      params: { source: "built-in simulation", n, eve_fraction: eve, noise, seed },
    };
    return finalize(res, sampleFraction, seed);
  }

  function expectedQBER(eve, noise) {
    const e = 0.25 * eve;
    return e * (1 - noise) + noise * (1 - e);
  }

  function qberSweep(param, values, n, trials, eve, noise, baseSeed) {
    baseSeed = baseSeed || 0;
    const means = [], stds = [];
    values.forEach((v, j) => {
      const qs = [];
      for (let t = 0; t < trials; t++) {
        const e = param === "eve" ? v : eve || 0;
        const z = param === "noise" ? v : noise || 0;
        qs.push(simulate(n, e, z, 0.25, baseSeed + 1000 * j + t).qberFull);
      }
      const m = qs.reduce((s, x) => s + x, 0) / qs.length;
      const sd = Math.sqrt(qs.reduce((s, x) => s + (x - m) * (x - m), 0) / qs.length);
      means.push(m); stds.push(sd);
    });
    return { means, stds };
  }

  // ------------------------------------------------------------ importer
  function ImportError(msg) { const e = new Error(msg); e.name = "ImportError"; return e; }

  function parseBits(text) {
    const c = String(text).replace(/[\s,;\[\]]/g, "");
    if (!c || /[^01]/.test(c)) throw ImportError("A key must contain only the characters 0 and 1.");
    return Array.from(c, (ch) => +ch);
  }
  function toBits(x, name) {
    if (typeof x === "string") return parseBits(x);
    const arr = Array.from(x, (v) => parseInt(v, 10));
    if (arr.some((v) => v !== 0 && v !== 1)) throw ImportError("'" + name + "' must contain only 0/1 values.");
    return arr;
  }
  const Z = new Set(["0", "z", "+", "r", "rect", "rectilinear", "h", "hv"]);
  const X = new Set(["1", "x", "\u00d7", "d", "diag", "diagonal", "da"]);
  function toBases(x, name) {
    if (typeof x === "string") x = Array.from(x.replace(/[\s,;\[\]]/g, ""));
    return Array.from(x, (v) => {
      const s = String(v).trim().toLowerCase();
      if (Z.has(s)) return 0;
      if (X.has(s)) return 1;
      throw ImportError("'" + name + "': unrecognised basis value '" + v + "' (use 0/1 or Z/X).");
    });
  }
  const ALIASES = {
    alice_bits: ["alice_bits", "alice_bit", "alice_key_bits", "alice", "bits", "sent_bits"],
    alice_bases: ["alice_bases", "alice_basis", "alice_bases_used", "sender_bases"],
    bob_bases: ["bob_bases", "bob_basis", "bob_bases_used", "receiver_bases"],
    bob_bits: ["bob_bits", "bob_bit", "bob_results", "bob_result", "bob_measurements", "bob_measurement", "bob"],
  };
  function pick(d, key) {
    const lower = {};
    Object.keys(d).forEach((k) => (lower[k.toLowerCase().trim()] = d[k]));
    for (const a of ALIASES[key]) if (a in lower) return lower[a];
    throw ImportError("Missing field for '" + key + "'. Accepted names: " + ALIASES[key].join(", ") + ".");
  }
  function fromArrays(ab, abs, bbs, bb, meta, sampleFraction, seed) {
    const a = toBits(ab, "alice_bits"), as = toBases(abs, "alice_bases");
    const bs = toBases(bbs, "bob_bases"), b = toBits(bb, "bob_bits");
    if (!(a.length === as.length && as.length === bs.length && bs.length === b.length))
      throw ImportError("Length mismatch: alice_bits=" + a.length + ", alice_bases=" + as.length +
        ", bob_bases=" + bs.length + ", bob_bits=" + b.length + ".");
    if (a.length < 2) throw ImportError("Need at least 2 transmitted qubits.");
    const res = {
      n: a.length, aliceBits: Uint8Array.from(a), aliceBases: Uint8Array.from(as),
      bobBases: Uint8Array.from(bs), bobBits: Uint8Array.from(b), eveHit: null,
      params: Object.assign({ source: "imported (Member 1)", n: a.length, seed }, meta || {}),
    };
    return finalize(res, sampleFraction, seed);
  }
  function loadJSON(text, sampleFraction, seed) {
    let d;
    try { d = JSON.parse(text); } catch (e) { throw ImportError("Not valid JSON: " + e.message); }
    if (!d || typeof d !== "object" || Array.isArray(d)) throw ImportError("JSON root must be an object.");
    const meta = {};
    ["eve_fraction", "noise", "description"].forEach((k) => { if (k in d) meta[k] = d[k]; });
    return fromArrays(pick(d, "alice_bits"), pick(d, "alice_bases"), pick(d, "bob_bases"), pick(d, "bob_bits"),
      meta, sampleFraction, seed);
  }
  function loadCSV(text, sampleFraction, seed) {
    const lines = String(text).split(/\r?\n/).filter((l) => l.trim());
    if (lines.length < 2) throw ImportError("CSV needs a header row and at least one data row.");
    const head = lines[0].split(",").map((h) => h.trim());
    const cols = {};
    head.forEach((h) => (cols[h] = []));
    lines.slice(1).forEach((l) => l.split(",").forEach((v, i) => { if (head[i] !== undefined) cols[head[i]].push(v.trim()); }));
    return fromArrays(pick(cols, "alice_bits"), pick(cols, "alice_bases"), pick(cols, "bob_bases"), pick(cols, "bob_bits"),
      {}, sampleFraction, seed);
  }
  function loadFile(name, text, sampleFraction, seed) {
    const n = name.toLowerCase();
    if (n.endsWith(".json")) return loadJSON(text, sampleFraction, seed);
    if (n.endsWith(".csv")) return loadCSV(text, sampleFraction, seed);
    throw ImportError("Unsupported file type - upload .json or .csv.");
  }

  // -------------------------------------------------------------- crypto
  const subtle = (root.crypto || {}).subtle;
  const enc = new TextEncoder();
  function DecryptionError(msg) { const e = new Error(msg); e.name = "DecryptionError"; return e; }
  function bitsToBytes(bits) {
    const out = new Uint8Array(Math.ceil(bits.length / 8));
    for (let i = 0; i < bits.length; i++) if (bits[i]) out[i >> 3] |= 0x80 >> (i & 7);
    return out;
  }
  function hex(u8) { return Array.from(u8, (b) => b.toString(16).padStart(2, "0")).join(""); }
  function randomBytes(n) { const u = new Uint8Array(n); root.crypto.getRandomValues(u); return u; }

  async function deriveAesKey(bits, salt) {
    if (bits.length < MIN_KEY_BITS)
      throw new Error("Agreed key has " + bits.length + " bits; at least " + MIN_KEY_BITS + " are required for the AES demo.");
    const base = await subtle.importKey("raw", bitsToBytes(bits), "HKDF", false, ["deriveKey"]);
    return subtle.deriveKey({ name: "HKDF", hash: "SHA-256", salt, info: enc.encode("qcs-demo-v1") },
      base, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
  }
  async function aesEncrypt(plain, bits) {
    const salt = randomBytes(16), nonce = randomBytes(12);
    const key = await deriveAesKey(bits, salt);
    const ct = new Uint8Array(await subtle.encrypt({ name: "AES-GCM", iv: nonce }, key, plain));
    return { mode: "AES-256-GCM", salt, nonce, ciphertext: ct };
  }
  async function aesDecrypt(pkt, bits) {
    const key = await deriveAesKey(bits, pkt.salt);
    try {
      return new Uint8Array(await subtle.decrypt({ name: "AES-GCM", iv: pkt.nonce }, key, pkt.ciphertext));
    } catch (e) {
      throw DecryptionError("Authentication tag mismatch: keys differ or data was modified.");
    }
  }
  function otpXor(data, bits) {
    const key = bitsToBytes(bits);
    if (key.length < data.length)
      throw new Error("One-time pad needs " + data.length * 8 + " key bits for this message; only " + bits.length + " available.");
    return data.map((d, i) => d ^ key[i]);
  }
  function otpEncrypt(plain, bits) { return { mode: "One-time pad (XOR)", ciphertext: otpXor(plain, bits) }; }
  function otpDecrypt(pkt, bits) { return otpXor(pkt.ciphertext, bits); }
  function tamper(pkt, bitIndex) {
    const ct = Uint8Array.from(pkt.ciphertext);
    ct[(bitIndex >> 3) % ct.length] ^= 1 << (bitIndex & 7);
    return Object.assign({}, pkt, { ciphertext: ct });
  }
  function bitErrors(a, b) {
    let s = 0;
    const m = Math.min(a.length, b.length);
    for (let i = 0; i < m; i++) { let x = a[i] ^ b[i]; while (x) { s += x & 1; x >>= 1; } }
    return s + 8 * Math.abs(a.length - b.length);
  }

  root.QCS = {
    QBER_THRESHOLD, MIN_KEY_BITS, BASIS, STATE, simulate, finalize, expectedQBER, qberSweep,
    parseBits, loadJSON, loadCSV, loadFile, fromArrays,
    bitsToBytes, hex, aesEncrypt, aesDecrypt, otpEncrypt, otpDecrypt, tamper, bitErrors, deriveAesKey,
  };
})(typeof globalThis !== "undefined" ? globalThis : window);
