import { test } from 'node:test';
import assert from 'node:assert/strict';
import { problems, decide, summary, sydneyHour, freshest } from './index.mjs';

const H = 3600000, M = 60000, now = Date.UTC(2026, 10, 13, 21, 0); // 8am Sydney (AEDT)
const healthy = { now, link4g: { connected: true, since: now - 7 * H }, wifi: { connected: true, since: now - 7 * H }, heartbeatAt: now - 10 * M, uptimeS: 25000 };

test('healthy unit: no problems, nothing said', () => {
  assert.deepEqual(problems(healthy), {});
  assert.deepEqual(decide({}, healthy, {}).messages, []);
});

test('a short 4G drop is not reported, a long one is', () => {
  assert.deepEqual(problems({ ...healthy, link4g: { connected: false, since: now - 5 * M } }), {});
  assert.match(problems({ ...healthy, link4g: { connected: false, since: now - 2 * H, reason: 'MQTT_KEEP_ALIVE_TIMEOUT' } }).offline4g, /2\.0 h.*KEEP_ALIVE/);
});

test('connected but no check-in = frozen, judged against how often it should check in', () => {
  assert.equal(problems({ ...healthy, heartbeatAt: now - 2 * H }).silent, undefined);   // hourly + slack
  assert.match(problems({ ...healthy, heartbeatAt: now - 3 * H }).silent, /silent.*hourly over Wi-Fi/);
  const on4g = { ...healthy, wifi: { connected: false, since: now - 9 * H } };
  assert.equal(problems({ ...on4g, heartbeatAt: now - 5 * H }).silent, undefined);      // 6-hourly on 4G alone
  assert.match(problems({ ...on4g, heartbeatAt: now - 8 * H }).silent, /every 6 h over 4G/);
  // with 4G down the offline problem covers it; no double report
  assert.equal(problems({ ...healthy, link4g: { connected: false, since: now - 2 * H }, heartbeatAt: now - 2 * H }).silent, undefined);
});

test('a problem is told once, reminded after 12 h, and cleared', () => {
  const p = { offline4g: '4G link offline for 1.0 h' };
  const a = decide({}, healthy, p);
  assert.equal(a.messages.length, 1);
  const b = decide(a.state, { ...healthy, now: now + H }, p);
  assert.equal(b.messages.length, 0);
  const c = decide(b.state, { ...healthy, now: now + 13 * H }, p);
  assert.match(c.messages[0], /Still/);
  const d = decide(c.state, { ...healthy, now: now + 14 * H }, {});
  assert.match(d.messages[0], /Cleared after 14\.0 h: 4G link back online/);
  assert.deepEqual(d.state.open, {});
});

test('uptime going backwards is a restart, counted for the summary', () => {
  const r = decide({ uptimeS: 30000 }, { ...healthy, uptimeS: 120 }, {});
  assert.match(r.messages[0], /restarted/);
  assert.equal(r.state.restarts, 1);
  assert.equal(decide({ uptimeS: 100 }, { ...healthy, uptimeS: 1900 }, {}).messages.length, 0);
});

test('daily summary reads like a report', () => {
  const s = summary('smoke-alert-bench-01', healthy, [{ type: 'wifi' }, { type: 'status', text: 'signal 25/31, up 6h' }], { restarts: 0 });
  assert.match(s, /Unit uptime: 6\.9 h, no restarts/);
  assert.match(s, /4G: online for 7\.0 h/);
  assert.match(s, /0 4G drops, 1 Wi-Fi drops/);
  assert.match(s, /Last status: signal 25\/31/);
});

test('the check-in is the newest of the shadow and the log (24 Nov 2026 false "silent 3.8 days")', () => {
  const shadow = { heartbeatAt: now - 98 * H, uptimeS: 2.6 * 86400 };
  const last = { type: 'status', text: 'Bench test STATUS: alarm quiet, up 161h, linked', path: 'wifi', at: now - 20 * M };
  assert.deepEqual(freshest(shadow, last), { heartbeatAt: now - 20 * M, uptimeS: 161 * 3600 });
  assert.equal(freshest(shadow, { ...last, uptime_s: 580000 }).uptimeS, 580000);
  assert.deepEqual(freshest({ heartbeatAt: now - M, uptimeS: 9 }, last), { heartbeatAt: now - M, uptimeS: 9 });
  assert.deepEqual(freshest(shadow, null), shadow);
  assert.equal(problems({ ...healthy, ...freshest(shadow, last) }).silent, undefined);
});

test('8am Sydney is detected', () => assert.equal(sydneyHour(now), 8));

test('a link that has never connected is not an outage', () => {
  const now = Date.parse('2026-11-16T06:47:00Z');
  const p = problems({ now, link4g: { connected: true, since: now - 3600e3 }, wifi: { connected: false, since: null } });
  assert.equal(p.offlineWifi, undefined);
});
