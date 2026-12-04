// Smoke alarm tone detector (AS ISO 8201 "temporal-three"): three ~0.5 s beeps, each
// followed by ~0.5 s silence, then ~1.5 s silence, repeating. Smoke alarms put the beep
// at roughly 2.9–3.5 kHz.
//
// Pure functions, no browser APIs, so the same code runs in the test page (fed from a
// Web Audio AnalyserNode) and in node for tests (fed from synthetic frames).
//
//   const d = createT3Detector({ frameMs: 50 });
//   each frame: d.push(bandRatio)  // share of energy in the alarm band, 0..1
//   d.result() -> { cycles, detected, firstAtMs, toneHeard, toneMs, bursts, firstToneAtMs }
//
// Two levels of "heard":
//   detected   the T3 pattern itself, three beeps ~1 s apart (the strong proof)
//   toneHeard  alarm-pitch sound held steadyMs (1.5 s) or more, or toneMinMs of it in 2+
//              bursts. Many alarms (the Emerald on the bench, 13 Nov) give one steady
//              tone while TEST is held, not T3: T3 is for smoke, not for a test press.
// The record says which, so a weak pass is never passed off as a strong one.
//
// State only changes after `hold` frames in a row agree, so a single-frame dip in the
// middle of a beep (a reflection, the phone moving) doesn't split it in two.

export function createT3Detector({ frameMs = 50, onRatio = 0.35, hold = 2, toneMinMs = 1000, steadyMs = 1500 } = {}) {
  let t = 0, on = false, onStart = 0, run = 0;
  const beeps = [];            // [{start, len}] in ms
  let cycles = 0, firstAtMs = null;
  let toneMs = 0, bursts = 0, firstToneAtMs = null, longest = 0;

  function closeBeep(start, end) {
    const len = end - start;
    toneMs += len; bursts++; longest = Math.max(longest, len);
    if (len >= 250 && len <= 900) beeps.push({ start, len });
    // A T3 cycle: 3 beeps whose starts are ~1 s apart, i.e. gaps of 0.7–1.3 s between starts.
    const n = beeps.length;
    if (n >= 3) {
      const a = beeps[n - 3], b = beeps[n - 2], c = beeps[n - 1];
      const g1 = b.start - a.start, g2 = c.start - b.start;
      if (g1 >= 700 && g1 <= 1300 && g2 >= 700 && g2 <= 1300) {
        cycles++;
        if (firstAtMs === null) firstAtMs = a.start;
        beeps.length = 0;      // count each group of three once
      }
    }
  }

  return {
    push(ratio) {
      const isOn = ratio >= onRatio;
      if (isOn !== on) {
        run++;
        if (run >= hold) {
          // The change really happened `hold - 1` frames ago.
          const at = t - (hold - 1) * frameMs;
          if (isOn) { on = true; onStart = at; if (firstToneAtMs === null) firstToneAtMs = at; }
          else { on = false; closeBeep(onStart, at); }
          run = 0;
        }
      } else run = 0;
      t += frameMs;
    },
    result() {
      // A tone still sounding counts towards toneMs, without closing it.
      const live = on ? t - onStart : 0;
      const ms = toneMs + live, b = bursts + (on ? 1 : 0), steady = Math.max(longest, live);
      return { ms: t, cycles, detected: cycles >= 1, firstAtMs, toneMs: ms, bursts: b, longestMs: steady,
               toneHeard: (ms >= toneMinMs && b >= 2) || steady >= steadyMs, firstToneAtMs };
    },
  };
}

// Share of spectrum energy inside [lo, hi] Hz, from a magnitude spectrum in dB
// (AnalyserNode.getFloatFrequencyData) or linear power. binHz = sampleRate / fftSize.
export function bandRatioFromDb(dbBins, binHz, lo = 2700, hi = 3700) {
  let band = 0, total = 0;
  for (let i = 1; i < dbBins.length; i++) {
    const p = Math.pow(10, dbBins[i] / 10);
    total += p;
    const f = i * binHz;
    if (f >= lo && f <= hi) band += p;
  }
  return total > 0 ? band / total : 0;
}
