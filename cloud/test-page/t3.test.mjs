// node --test cloud/test-page/t3.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createT3Detector } from './t3.mjs';

const FRAME = 50;
// Feed a pattern of [on?, ms] segments, with optional noise on the band ratio.
function feed(det, pattern, { noise = 0, onLevel = 0.8, offLevel = 0.05, seed = 1 } = {}) {
  let s = seed;
  const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  for (const [on, ms] of pattern) {
    for (let t = 0; t < ms; t += FRAME) det.push((on ? onLevel : offLevel) + (rnd() - 0.5) * noise);
  }
}
const T3 = [[1, 500], [0, 500], [1, 500], [0, 500], [1, 500], [0, 1500]];

test('one clean T3 cycle is detected', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [[0, 1000], ...T3]);
  assert.equal(d.result().detected, true);
  assert.equal(d.result().firstAtMs, 1000);
});

test('three cycles counted as three', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [...T3, ...T3, ...T3]);
  assert.equal(d.result().cycles, 3);
});

test('noisy room still detects', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [[0, 700], ...T3, ...T3], { noise: 0.3 });
  assert.ok(d.result().cycles >= 1);
});

test('a continuous tone is not the T3 pattern, but is an alarm tone heard', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [[1, 8000]]);
  assert.equal(d.result().detected, false);
  assert.equal(d.result().toneHeard, true);
});

test('the Emerald test press: one steady 3 s tone is heard', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [[0, 2200], [1, 3050], [0, 5000]]);
  assert.equal(d.result().toneHeard, true);
  assert.equal(d.result().firstToneAtMs, 2200);
});

test('a 1 s tone on its own is not enough', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [[0, 1000], [1, 1000], [0, 5000]]);
  assert.equal(d.result().toneHeard, false);
});

test('single chirps (low-battery style) are not an alarm', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [[1, 100], [0, 5000], [1, 100], [0, 5000], [1, 100], [0, 5000]]);
  assert.equal(d.result().detected, false);
});

test('silence is not an alarm', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [[0, 10000]], { noise: 0.2 });
  assert.equal(d.result().detected, false);
});

test('a one-frame dip inside a beep does not split it', () => {
  const d = createT3Detector({ frameMs: FRAME });
  const dipped = [[1, 200], [0, 50], [1, 250], [0, 500]];
  feed(d, [[0, 500], ...dipped, ...dipped, ...dipped, [0, 1500]]);
  assert.equal(d.result().detected, true);
});

test('alarm-pitch bursts without a clean pattern count as tone heard, not T3', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [[0, 500], [1, 700], [0, 300], [1, 700], [0, 2000]]);
  const r = d.result();
  assert.equal(r.detected, false);
  assert.equal(r.toneHeard, true);
});

test('one short blip is not tone heard', () => {
  const d = createT3Detector({ frameMs: FRAME });
  feed(d, [[0, 500], [1, 300], [0, 3000]]);
  assert.equal(d.result().toneHeard, false);
});
