// Smoke Alert ingest: the one place a unit's events turn into alerts.
//
// The unit only reports (DESIGN.md section 5). It publishes JSON over MQTT to
// smokealert/<unit>/events, and an AWS IoT rule hands every message to this function,
// along with AWS's own connect/disconnect events for any smoke-alert-* client.
//
// Bench routing for now: everything goes to the Mr Sparky - Contractors Telegram
// (Frankie's bot, the same chat the SMS bench test used). Texts through Twilio are
// wired but switched off until ALERT_NUMBERS is set AND a dedicated alert number
// exists, because the only Twilio numbers today are Henri, Charlie and Frankie, and
// customer alerts must not come from the recruiting line.

// The SDK is loaded on first use (the Lambda runtime has it), so describe() can be tested
// on a PC with plain node and no node_modules.
let cached;
async function secrets() {
  if (!cached) {
    const { SecretsManagerClient, GetSecretValueCommand } = await import('@aws-sdk/client-secrets-manager');
    const r = await new SecretsManagerClient({}).send(new GetSecretValueCommand({ SecretId: process.env.SECRET_ID || 'mr-sparky/portal' }));
    cached = JSON.parse(r.SecretString);
  }
  return cached;
}

const ICON = { alarm: '🔥', cleared: '✅', test: '🧪', status: '📶', started: '🔌', mains: '⚡', battery: '🔋', offline: '⚠️', online: '🔗', wifi: '📡', heard: '🔊' };
const TEXT_THESE = new Set(['alarm', 'cleared', 'test', 'offline', 'mains']);
// Routine check-ins (hourly over Wi-Fi, 6-hourly over 4G, the weekly one) are kept in the logs and the
// portal's history but not posted: the group only hears what someone may need to act on (Steven, 23 Nov 2026).
// A status that says the data link is back is not routine: it closes a "4G data link lost" line.
export const postToGroup = (d) => !(d.type === 'status' && !/^Data link back up/i.test(d.text || ''));

// Two shapes arrive: a unit's own event {unit, type, text, ...} and an AWS presence
// event {clientId, eventType: connected|disconnected, disconnectReason, ...}.
export function describe(ev) {
  if (ev && ev.eventType) {
    const unit = ev.clientId;
    if (!/^smoke-alert-/.test(unit || '')) return null;      // someone else's client, not ours
    // DUPLICATE_CLIENTID = the unit reconnected before AWS had timed out its old session,
    // so AWS closed the old one. That is a reconnection, not the unit going offline.
    if (ev.eventType === 'disconnected' && ev.disconnectReason === 'DUPLICATE_CLIENTID') return null;
    // Dual connection: "<unit>" is the 4G link, "<unit>-wifi" the Wi-Fi one (DESIGN.md section 4).
    // Wi-Fi dropping is only a note; the 4G link dropping is the offline alert.
    const wifi = unit.endsWith('-wifi');
    const base = wifi ? unit.slice(0, -5) : unit;
    const link = wifi ? 'Wi-Fi link' : '4G link';
    // "connected" is not posted: the unit says so itself, with more detail ("Data link back
    // up", "Wi-Fi link up (network, signal)"), and two messages for one event is noise.
    if (ev.eventType !== 'disconnected') return null;
    return { unit: base, type: wifi ? 'wifi' : 'offline', path: wifi ? 'wifi' : '4g', text: `${link} went offline (${ev.disconnectReason || 'no reason given'})` };
  }
  if (!ev || !ev.unit || !ev.type) return null;
  return { unit: ev.unit, id: ev.id, type: ev.type, path: ev.path || '4g', text: ev.text || ev.type };
}

// Dual connection: every event arrives twice (Wi-Fi and 4G) with the same id. The first
// copy claims the id in DynamoDB; the second finds it taken and is dropped. Ids expire
// after a day (TTL), and an event without an id (older firmware) is never deduplicated.
let ddb;
export async function firstCopy(unit, id, put) {
  if (!id) return true;
  try {
    await put({ pk: `${unit}#${id}`, ttl: Math.floor(Date.now() / 1000) + 86400 });
    return true;
  } catch (e) {
    if (e.name === 'ConditionalCheckFailedException') return false;
    console.error('dedup check failed, sending anyway', e);   // an alert twice beats an alert lost
    return true;
  }
}
// prefix UNIT# = what an inspection page reads; LOG# = every event, for the watchdog (cloud/watch).
async function remember(d, prefix = 'UNIT#') {
  const at = Date.now();
  if (!ddb) await claim(null);   // creates the client
  const { PutItemCommand } = await import('@aws-sdk/client-dynamodb');
  await ddbClient.send(new PutItemCommand({ TableName: process.env.TESTS_TABLE || 'smoke-alert-tests', Item: {
    pk: { S: `${prefix}${d.unit}` }, sk: { S: `EV#${at}#${d.id || ''}` }, ttl: { N: String(Math.floor(at / 1000) + 30 * 86400) },
    data: { S: JSON.stringify({ type: d.type, text: d.text, path: d.path, at, ...(Number.isFinite(d.uptime_s) ? { uptime_s: d.uptime_s } : {}) }) } } }));
}
let ddbClient;
async function claim(item) {
  if (!ddb) {
    const { DynamoDBClient, PutItemCommand } = await import('@aws-sdk/client-dynamodb');
    const c = ddbClient = new DynamoDBClient({});
    ddb = (it) => c.send(new PutItemCommand({ TableName: process.env.SEEN_TABLE || 'smoke-alert-seen',
      Item: { pk: { S: it.pk }, ttl: { N: String(it.ttl) } }, ConditionExpression: 'attribute_not_exists(pk)' }));
  }
  return item && ddb(item);
}

async function telegram(s, text) {
  const r = await fetch(`https://api.telegram.org/bot${s.telegramBotToken}/sendMessage`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ chat_id: s.telegramChatId, text }),
  });
  if (!r.ok) console.error('telegram', r.status, await r.text());
}

async function sms(s, to, body) {
  const from = process.env.ALERT_FROM;
  if (!from) return;
  const auth = Buffer.from(`${s.twilioAccountSid}:${s.twilioAuthToken}`).toString('base64');
  const r = await fetch(`https://api.twilio.com/2010-04-01/Accounts/${s.twilioAccountSid}/Messages.json`, {
    method: 'POST', headers: { authorization: `Basic ${auth}`, 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ From: from, To: to, Body: body }),
  });
  if (!r.ok) console.error('twilio', to, r.status, await r.text());
}

// Every message we keep also goes to the Smoke Alert cloud (smoke-alert-api, Sydney), which
// keeps the unit register and the fleet page (smoke-alert-cloud/lib/iot.mjs). Presence goes
// there too, and the cloud decides when a dropped link is an outage: only after it has stayed
// down for the grace period, so a blip the modem recovers from in seconds says nothing.
// If the cloud can't be reached, or has no unit for this board, the drop is posted here at
// once, the way it always was, so an outage is never lost.
let lambda;
export async function forward(event) {
  if (!process.env.CLOUD_FN) return { skipped: true };
  try {
    if (!lambda) {
      const { LambdaClient, InvokeCommand } = await import('@aws-sdk/client-lambda');
      const c = new LambdaClient({ region: process.env.CLOUD_REGION || 'ap-southeast-2' });
      lambda = (payload) => c.send(new InvokeCommand({ FunctionName: process.env.CLOUD_FN, Payload: Buffer.from(JSON.stringify(payload)) }));
    }
    const r = await lambda({ iot: event });
    if (r.FunctionError) throw new Error(`cloud: ${Buffer.from(r.Payload || []).toString()}`);
    return JSON.parse(Buffer.from(r.Payload || []).toString() || '{}') || {};
  } catch (e) {
    console.error('forward', e);
    return { failed: true };
  }
}

export const handler = async (event) => {
  console.log(JSON.stringify(event));
  if (event && event.eventType) {
    const d = describe(event);
    if (event.eventType !== 'connected' && !d) return { ok: true, ignored: true };   // e.g. DUPLICATE_CLIENTID
    const r = await forward(event);
    if (!d || !(r.failed || r.skipped || r.ignored)) return { ok: true, forwarded: r };
    const s = await secrets();   // the cloud didn't take it: say it now, as before
    await telegram(s, `${ICON[d.type] || 'ℹ️'} ${d.unit}: ${d.text}
(via ${d.path === 'wifi' ? 'Wi-Fi' : '4G data'})`);
    return { ok: true, posted: true, forwarded: r };
  }
  const d = describe(event);
  if (!d) return { ok: true, ignored: true };
  if (!(await firstCopy(d.unit, d.id, claim))) { console.log('duplicate', d.unit, d.id, d.path); return { ok: true, duplicate: true }; }
  // What the unit itself reports during an inspection goes on record, so the test page
  // (cloud/inspect) can put it beside the phone's recording.
  if (d.type === 'test' || d.type === 'heard') await remember(d).catch((e) => console.error('remember', e));
  await remember(d, 'LOG#').catch((e) => console.error('log', e));
  const s = await secrets();
  const line = `${ICON[d.type] || 'ℹ️'} ${d.unit}: ${d.text}`;
  if (postToGroup(d)) await telegram(s, `${line}\n(via ${d.path === 'wifi' ? 'Wi-Fi' : '4G data'})`);
  const to = (process.env.ALERT_NUMBERS || '').split(',').map((x) => x.trim()).filter(Boolean);
  if (TEXT_THESE.has(d.type)) for (const n of to) await sms(s, n, line);
  await forward(event);   // after the alert is out: the register must never slow an alarm down
  return { ok: true };
};
