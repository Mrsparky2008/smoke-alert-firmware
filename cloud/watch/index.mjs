// Smoke Alert watchdog: runs every hour in AWS, so a unit is watched whether or not
// anybody's PC is on.
//
// What it reads, per unit:
//   - fleet indexing: is each link (4G "<unit>", Wi-Fi "<unit>-wifi") connected, since when
//   - the last check-in: the newest message from the board, whichever is later of LOG#<unit> in
//     smoke-alert-tests (every event ingest saw, over Wi-Fi or 4G) and the device shadow (written only
//     when a message goes over 4G). The board's status comes from its own main loop, so a silence
//     catches a unit that has hung while the modem keeps MQTT open (AWS would still show it
//     "connected"). uptime going DOWN between two looks = the unit restarted.
//     The 30-minute shadow write this used to rely on was removed from the firmware to save SIM data,
//     after which the shadow went stale whenever Wi-Fi was up (24 Nov 2026: "silent 3.8 days" while
//     the board was checking in hourly).
//
// It speaks only when something changes (a problem starts, is still there 12 h later, or
// clears) and once a day at 8am Sydney with a summary. State lives at WATCH#<unit>/STATE.

const UNITS = (process.env.UNITS || 'smoke-alert-bench-01').split(',').map((s) => s.trim()).filter(Boolean);
const TABLE = process.env.TESTS_TABLE || 'smoke-alert-tests';
// The board's status: hourly while Wi-Fi is up, every 6 h on 4G alone. Late = one missed, plus slack.
const STATUS_WIFI_MS = 1 * 3600 * 1000, STATUS_4G_MS = 6 * 3600 * 1000;
const LATE_SLACK_MS = 75 * 60 * 1000;
const OFFLINE_GRACE_MS = 10 * 60 * 1000;       // a quick reconnect is not worth a message
const REMIND_MS = 12 * 3600 * 1000;
const SUMMARY_HOUR = Number(process.env.SUMMARY_HOUR || 8);

const ago = (ms) => {
  if (ms == null || !isFinite(ms)) return 'unknown';
  const m = Math.round(ms / 60000);
  if (m < 90) return `${m} min`;
  const h = ms / 3600000;
  return h < 48 ? `${h.toFixed(1)} h` : `${(h / 24).toFixed(1)} days`;
};

// Pure: what is wrong right now. obs = { now, link4g:{connected,since}, wifi:{connected,since},
// heartbeatAt, uptimeS }. Returns a map problemKey -> sentence.
export function problems(obs) {
  const p = {};
  const { now } = obs;
  // A link with no timestamp has never connected (a new unit whose Wi-Fi isn't set up yet).
  // That is not an outage, and "offline for 20773 days" (since 1970) helps nobody.
  if (obs.link4g && !obs.link4g.connected && obs.link4g.since && now - obs.link4g.since > OFFLINE_GRACE_MS)
    p.offline4g = `4G link offline for ${ago(now - obs.link4g.since)}${obs.link4g.reason ? ` (${obs.link4g.reason})` : ''}`;
  if (obs.wifi && !obs.wifi.connected && obs.wifi.since && now - obs.wifi.since > OFFLINE_GRACE_MS)
    p.offlineWifi = `Wi-Fi link offline for ${ago(now - obs.wifi.since)}`;
  // Only meaningful while 4G is up: when it is down the offline problem already says it.
  const onWifi = !!obs.wifi?.connected;
  const every = onWifi ? STATUS_WIFI_MS : STATUS_4G_MS;
  if ((obs.link4g?.connected || onWifi) && obs.heartbeatAt && now - obs.heartbeatAt > every + LATE_SLACK_MS)
    p.silent = `Unit connected but silent: last check-in ${ago(now - obs.heartbeatAt)} ago (expected ${onWifi ? 'hourly over Wi-Fi' : 'every 6 h over 4G'}). It may have frozen.`;
  return p;
}

// Pure: the latest check-in and uptime, from the shadow and the newest logged message, whichever is later.
// A logged status without uptime_s (before ingest logged it) gives it from its text, "up 161h".
export function freshest(shadow = {}, last = null) {
  const at = last?.at || null;
  let up = Number.isFinite(last?.uptime_s) ? last.uptime_s : null;
  if (up == null && last?.text) { const m = /\bup (\d+)h\b/.exec(last.text); if (m) up = Number(m[1]) * 3600; }
  if (at && (!shadow.heartbeatAt || at >= shadow.heartbeatAt)) return { heartbeatAt: at, uptimeS: up ?? shadow.uptimeS ?? null };
  return { heartbeatAt: shadow.heartbeatAt ?? at, uptimeS: shadow.uptimeS ?? up };
}

// Pure: compare with last time and decide what to say. Returns { messages, state }.
export function decide(prev = {}, obs, current) {
  const messages = [];
  const open = { ...(prev.open || {}) };
  for (const [k, text] of Object.entries(current)) {
    if (!open[k]) { messages.push(`⚠️ ${text}`); open[k] = { since: obs.now, told: obs.now }; }
    else if (obs.now - open[k].told > REMIND_MS) { messages.push(`⚠️ Still: ${text}`); open[k].told = obs.now; }
  }
  for (const k of Object.keys(open)) {
    if (!current[k]) { messages.push(`✅ Cleared after ${ago(obs.now - open[k].since)}: ${LABEL[k] || k}`); delete open[k]; }
  }
  // A restart: uptime went backwards since the last look.
  if (prev.uptimeS != null && obs.uptimeS != null && obs.uptimeS < prev.uptimeS)
    messages.push(`🔁 Unit restarted (up ${ago(obs.uptimeS * 1000)} now, was ${ago(prev.uptimeS * 1000)}).`);
  const restarts = (prev.restarts || 0) + (prev.uptimeS != null && obs.uptimeS != null && obs.uptimeS < prev.uptimeS ? 1 : 0);
  return { messages, state: { ...prev, open, uptimeS: obs.uptimeS ?? prev.uptimeS, restarts } };
}
const LABEL = { offline4g: '4G link back online', offlineWifi: 'Wi-Fi link back online', silent: 'unit checking in again' };

// Pure: the daily summary.
export function summary(unit, obs, events, state) {
  const count = (t) => events.filter((e) => e.type === t).length;
  const status = [...events].reverse().find((e) => e.type === 'status');
  const lines = [
    `📊 Daily check: ${unit}`,
    `Unit uptime: ${obs.uptimeS != null ? ago(obs.uptimeS * 1000) : 'unknown'}` + (state.restarts ? ` (${state.restarts} restart${state.restarts > 1 ? 's' : ''} in the last day)` : ', no restarts'),
    `4G: ${obs.link4g?.connected ? `online for ${ago(obs.now - obs.link4g.since)}` : `OFFLINE for ${ago(obs.now - (obs.link4g?.since || 0))}`}`,
    `Wi-Fi: ${obs.wifi?.connected ? `online for ${ago(obs.now - obs.wifi.since)}` : obs.wifi?.since ? `offline for ${ago(obs.now - obs.wifi.since)}` : 'never connected (not set up)'}`,
    `Last check-in: ${obs.heartbeatAt ? `${ago(obs.now - obs.heartbeatAt)} ago` : 'none seen'}`,
    `Last 24 h: ${count('offline')} 4G drops, ${count('wifi')} Wi-Fi drops, ${count('started')} starts, ${count('alarm')} alarms, ${count('test')} tests`,
  ];
  if (status) lines.push(`Last status: ${status.text}`);
  return lines.join('\n');
}

export function sydneyHour(now) {
  return Number(new Intl.DateTimeFormat('en-AU', { timeZone: 'Australia/Sydney', hour: 'numeric', hourCycle: 'h23' }).format(new Date(now)));
}

// ---------------- AWS side ----------------
let sdk;
async function aws() {
  if (!sdk) {
    const [i, d, p, s] = await Promise.all([import('@aws-sdk/client-iot'), import('@aws-sdk/client-dynamodb'),
      import('@aws-sdk/client-iot-data-plane'), import('@aws-sdk/client-secrets-manager')]);
    sdk = { i, d, p, s, iot: new i.IoTClient({}), ddb: new d.DynamoDBClient({}),
      data: new p.IoTDataPlaneClient({ endpoint: `https://${process.env.IOT_ENDPOINT}` }), sm: new s.SecretsManagerClient({}) };
  }
  return sdk;
}

async function observe(unit, now) {
  const { iot, i, data, p } = await aws();
  const r = await iot.send(new i.SearchIndexCommand({ queryString: `thingName:${unit}*`, maxResults: 5 }));
  const link = (name) => {
    const c = r.things?.find((t) => t.thingName === name)?.connectivity;
    return c ? { connected: !!c.connected, since: Number(c.timestamp) || null, reason: c.disconnectReason } : null;
  };
  let heartbeatAt = null, uptimeS = null;
  try {
    const sh = await data.send(new p.GetThingShadowCommand({ thingName: unit }));
    const doc = JSON.parse(Buffer.from(sh.payload).toString());
    uptimeS = doc.state?.reported?.uptime_s ?? null;
    const ts = doc.metadata?.reported?.uptime_s?.timestamp;
    heartbeatAt = ts ? ts * 1000 : null;
  } catch (e) { console.error('shadow', unit, e.name); }
  let last = null;
  try { last = await lastEvent(unit); } catch (e) { console.error('log', unit, e.name); }
  return { now, link4g: link(unit), wifi: link(`${unit}-wifi`), ...freshest({ heartbeatAt, uptimeS }, last) };
}

async function events(unit, now) {
  const { ddb, d } = await aws();
  const r = await ddb.send(new d.QueryCommand({ TableName: TABLE, KeyConditionExpression: 'pk = :p AND sk >= :s',
    ExpressionAttributeValues: { ':p': { S: `LOG#${unit}` }, ':s': { S: `EV#${now - 86400000}` } } }));
  return (r.Items || []).map((it) => JSON.parse(it.data.S));
}

async function lastEvent(unit) {
  const { ddb, d } = await aws();
  const r = await ddb.send(new d.QueryCommand({ TableName: TABLE, KeyConditionExpression: 'pk = :p AND begins_with(sk, :s)',
    ExpressionAttributeValues: { ':p': { S: `LOG#${unit}` }, ':s': { S: 'EV#' } }, ScanIndexForward: false, Limit: 1 }));
  return r.Items?.[0] ? JSON.parse(r.Items[0].data.S) : null;
}

async function loadState(unit) {
  const { ddb, d } = await aws();
  const r = await ddb.send(new d.GetItemCommand({ TableName: TABLE, Key: { pk: { S: `WATCH#${unit}` }, sk: { S: 'STATE' } } }));
  return r.Item ? JSON.parse(r.Item.data.S) : {};
}
async function saveState(unit, st) {
  const { ddb, d } = await aws();
  await ddb.send(new d.PutItemCommand({ TableName: TABLE, Item: { pk: { S: `WATCH#${unit}` }, sk: { S: 'STATE' }, data: { S: JSON.stringify(st) } } }));
}

let secret;
async function telegram(text) {
  const { sm, s } = await aws();
  if (!secret) secret = JSON.parse((await sm.send(new s.GetSecretValueCommand({ SecretId: process.env.SECRET_ID || 'mr-sparky/portal' }))).SecretString);
  const r = await fetch(`https://api.telegram.org/bot${secret.telegramBotToken}/sendMessage`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ chat_id: secret.telegramChatId, text }) });
  if (!r.ok) console.error('telegram', r.status, await r.text());
}

export const handler = async (event = {}) => {
  const now = Date.now();
  const out = [];
  for (const unit of UNITS) {
    const obs = await observe(unit, now);
    const prev = await loadState(unit);
    const { messages, state } = decide(prev, obs, problems(obs));
    if (messages.length) await telegram(`${unit}:\n${messages.join('\n')}`);
    const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Australia/Sydney' }).format(new Date(now));
    if (event.summary || (sydneyHour(now) === SUMMARY_HOUR && state.summaryDay !== today)) {
      await telegram(summary(unit, obs, await events(unit, now), state));
      if (!event.summary) { state.summaryDay = today; state.restarts = 0; }
    }
    await saveState(unit, state);
    out.push({ unit, obs, messages });
  }
  console.log(JSON.stringify(out));
  return out;
};
