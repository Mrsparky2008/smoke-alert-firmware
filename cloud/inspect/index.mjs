// Smoke Alert inspection: the web link a tester opens on their phone (DESIGN.md 8d).
//
// One Lambda behind a function URL serves the page and its small API:
//   GET  /?c=<code>              the test page (cloud/test-page, bundled alongside)
//   GET  /t3.mjs                 the alarm-tone detector the page imports
//   GET  /api/test?c=            what is being tested, and which links the unit is on
//   POST /api/start  {c}         unit into inspection mode (TESTMODE), so presses don't alert
//   POST /api/trigger {c}        the unit presses TEST itself (ALARMTEST)
//   POST /api/step   {c}         marks the start of a press step (server clock)
//   GET  /api/events?c=&since=   what the unit itself reported since then (test / heard)
//   POST /api/report {c, ...}    the finished record + recordings + photos; returns its link
//   GET  /r/<id>                 the record, as a page
//   GET  /a/<id>/<name>          a recording or photo in that record
//
// The code in the link is the only key: 128 random bits, made by newtest.ps1, good for
// one record and a handful of remote triggers. The unit hears commands on whichever link
// is up, Wi-Fi first (4G data costs money; Wi-Fi doesn't).
import { readFileSync } from 'node:fs';
import { randomBytes, createHash, createHmac } from 'node:crypto';

const TABLE = process.env.TESTS_TABLE || 'smoke-alert-tests';
const BUCKET = process.env.TESTS_BUCKET;
const IOT_ENDPOINT = process.env.IOT_ENDPOINT;
const MAX_TRIGGERS = 5;
const PRESS_SECONDS = 5;

let sdk;
async function aws() {
  if (!sdk) {
    const d = await import('@aws-sdk/client-dynamodb');
    const i = await import('@aws-sdk/client-iot');
    const p = await import('@aws-sdk/client-iot-data-plane');
    const s = await import('@aws-sdk/client-s3');
    const m = await import('@aws-sdk/client-secrets-manager');
    sdk = {
      d, i, p, s, m,
      ddb: new d.DynamoDBClient({}), iot: new i.IoTClient({}),
      data: new p.IoTDataPlaneClient({ endpoint: `https://${IOT_ENDPOINT}` }), s3: new s.S3Client({}),
      sm: new m.SecretsManagerClient({}),
    };
  }
  return sdk;
}

const json = (code, body) => ({ statusCode: code, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' }, body: JSON.stringify(body) });
const html = (body, code = 200) => ({ statusCode: code, headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' }, body });
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

async function getItem(pk, sk) {
  const { ddb, d } = await aws();
  const r = await ddb.send(new d.GetItemCommand({ TableName: TABLE, Key: { pk: { S: pk }, sk: { S: sk } } }));
  return r.Item ? JSON.parse(r.Item.data.S) : null;
}
async function putItem(pk, sk, data) {
  const { ddb, d } = await aws();
  await ddb.send(new d.PutItemCommand({ TableName: TABLE, Item: { pk: { S: pk }, sk: { S: sk }, data: { S: JSON.stringify(data) } } }));
}

async function testFor(code) {
  if (!/^[a-f0-9]{32}$/.test(code || '')) return null;
  return getItem(`CODE#${code}`, 'META');
}

// Which of the unit's two connections AWS can see right now (fleet indexing).
async function links(unit) {
  const { iot, i } = await aws();
  const r = await iot.send(new i.SearchIndexCommand({ queryString: `thingName:${unit}*`, maxResults: 5 }));
  const up = (name) => !!r.things?.find((t) => t.thingName === name)?.connectivity?.connected;
  return { wifi: up(`${unit}-wifi`), '4g': up(unit) };
}

async function command(unit, text) {
  const l = await links(unit);
  const path = l.wifi ? 'wifi' : l['4g'] ? '4g' : null;
  if (!path) return null;
  const { data, p } = await aws();
  const topic = path === 'wifi' ? `smokealert/${unit}-wifi/cmd` : `smokealert/${unit}/cmd`;
  await data.send(new p.PublishCommand({ topic, qos: 1, payload: Buffer.from(text) }));
  return path;
}

async function unitEvents(unit, since) {
  const { ddb, d } = await aws();
  const r = await ddb.send(new d.QueryCommand({
    TableName: TABLE, KeyConditionExpression: 'pk = :p AND sk > :s',
    ExpressionAttributeValues: { ':p': { S: `UNIT#${unit}` }, ':s': { S: `EV#${since}` } },
  }));
  return (r.Items || []).map((it) => JSON.parse(it.data.S));
}

async function telegram(text) {
  const { sm, m } = await aws();
  const s = JSON.parse((await sm.send(new m.GetSecretValueCommand({ SecretId: 'mr-sparky/portal' }))).SecretString);
  await fetch(`https://api.telegram.org/bot${s.telegramBotToken}/sendMessage`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ chat_id: s.telegramChatId, text }),
  });
}

// A presigned S3 PUT (SigV4, query-string form), so the phone uploads the recording
// straight to storage. Through this function the body limit is 6 MB, and an 8-minute
// test recorded at the iPhone's default quality is more than that (13 Nov, 8:46).
// Hand-rolled with node:crypto so the Lambda needs no bundled presigner package.
export function presignPut({ bucket, key, region, accessKeyId, secretAccessKey, sessionToken, expires = 900, now = new Date() }) {
  const host = `${bucket}.s3.${region}.amazonaws.com`;
  const amzDate = now.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '');
  const day = amzDate.slice(0, 8);
  const scope = `${day}/${region}/s3/aws4_request`;
  const enc = (v) => encodeURIComponent(v).replace(/[!'()*]/g, (c) => '%' + c.charCodeAt(0).toString(16).toUpperCase());
  const uri = '/' + key.split('/').map(enc).join('/');
  const params = { 'X-Amz-Algorithm': 'AWS4-HMAC-SHA256', 'X-Amz-Credential': `${accessKeyId}/${scope}`, 'X-Amz-Date': amzDate,
    'X-Amz-Expires': String(expires), 'X-Amz-SignedHeaders': 'host' };
  if (sessionToken) params['X-Amz-Security-Token'] = sessionToken;
  const query = Object.keys(params).sort().map((k) => `${enc(k)}=${enc(params[k])}`).join('&');
  const canonical = ['PUT', uri, query, `host:${host}\n`, 'host', 'UNSIGNED-PAYLOAD'].join('\n');
  const toSign = ['AWS4-HMAC-SHA256', amzDate, scope, createHash('sha256').update(canonical).digest('hex')].join('\n');
  const h = (k, v) => createHmac('sha256', k).update(v).digest();
  const signing = h(h(h(h('AWS4' + secretAccessKey, day), region), 's3'), 'aws4_request');
  const sig = createHmac('sha256', signing).update(toSign).digest('hex');
  return `https://${host}${uri}?${query}&X-Amz-Signature=${sig}`;
}

const DATA_URL = /^data:([a-z]+\/[a-z0-9.+-]+)(?:;[^,]*)?;base64,(.+)$/;
async function putFile(key, dataUrl) {
  const m = DATA_URL.exec(dataUrl || '');
  if (!m) return null;
  const { s3, s } = await aws();
  const body = Buffer.from(m[2], 'base64');
  await s3.send(new s.PutObjectCommand({ Bucket: BUCKET, Key: key, Body: body, ContentType: m[1] }));
  return { key, type: m[1], bytes: body.length };
}

export function reportPage(rec, base) {
  const when = new Date(rec.finishedAt).toLocaleString('en-AU', { timeZone: 'Australia/Sydney', dateStyle: 'medium', timeStyle: 'short' });
  const rows = rec.steps.map((s) => {
    const unit = s.unit?.length ? s.unit.map((e) => esc(e.text)).join('<br>') : '<span class="muted">nothing reported</span>';
    const files = [
      s.audio ? `<audio controls preload="none" src="${base}/a/${rec.id}/${esc(s.audio.key.split('/').pop())}"></audio>` : '',
      s.photo ? `<img alt="Date label" src="${base}/a/${rec.id}/${esc(s.photo.key.split('/').pop())}">` : '',
    ].join('');
    return `<section class="card"><h2>${esc(s.name)} <span class="${s.heard ? 'ok' : 'bad'}">${s.heard ? 'PASS' : 'NOT HEARD'}</span></h2>
      <div class="row"><span>Heard by the phone</span><span>${s.heard ? `after ${esc(s.secondsToSound)} s${s.pattern === 'T3' ? ', T3 pattern confirmed' : ', alarm tone (pattern not confirmed)'}` : 'no'}</span></div>
      <div class="row"><span>Reported by the unit</span><span>${unit}</span></div>
      ${s.cleaned != null ? `<div class="row"><span>Cleaned</span><span>${s.cleaned ? 'yes' : 'no'}</span></div>` : ''}
      ${files}</section>`;
  }).join('');
  const all = rec.steps.every((s) => s.heard);
  return `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Smoke alarm test record</title><style>
:root{--bg:#fff;--fg:#1d1d1b;--muted:#6b6a65;--line:#e3e1d9;--card:#f6f5f1;--ok:#1d7a4e;--bad:#b3261e}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--fg:#f0efe9;--muted:#a3a29b;--line:#33322f;--card:#1f1e1c;--ok:#5dcaa5;--bad:#f09595}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:560px;margin:0 auto;padding:20px 16px 48px}h1{font-size:22px;margin:0}h2{font-size:17px;margin:0 0 8px;display:flex;justify-content:space-between}
.muted{color:var(--muted)}.ok{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin:12px 0}
.row{display:flex;justify-content:space-between;gap:12px;padding:5px 0;border-bottom:1px solid var(--line);font-size:15px}.row span:last-child{text-align:right}
audio{width:100%;margin-top:10px}img{max-width:100%;border-radius:8px;margin-top:10px}</style>
<main><h1>Smoke alarm test record</h1><p class="muted">${esc(rec.site)} · ${esc(rec.state)} · ${esc(when)}</p>
<p class="${all ? 'ok' : 'bad'}">${all ? 'All alarms passed' : 'Something failed: call Mr Sparky'}</p>
<div class="card"><div class="row"><span>Unit</span><span>${esc(rec.unit)}</span></div>
<div class="row"><span>Unit's link at the time</span><span>${esc(rec.path === 'wifi' ? 'Wi-Fi' : rec.path === '4g' ? '4G' : 'offline')}</span></div>
<div class="row"><span>Record</span><span>${esc(rec.id.slice(0, 8))}</span></div>
${(rec.recordings || []).length ? `<p class="muted" style="margin:10px 0 0">The whole test, as the phone heard it${rec.recordings.length > 1 ? ` (${rec.recordings.length} parts: the microphone was restarted)` : ''}:</p>` +
  rec.recordings.map((r) => `<audio controls preload="none" src="${base}/a/${rec.id}/${esc(r.key.split('/').pop())}"></audio>`).join('') : ''}</div>
${rows}<p class="muted">Test record kept by Mr Sparky.</p></main></html>`;
}

export const handler = async (event) => {
  const method = event.requestContext?.http?.method || 'GET';
  const path = event.rawPath || '/';
  const q = event.queryStringParameters || {};
  const base = `https://${event.requestContext?.domainName}`;
  let body = {};
  if (method === 'POST') {
    try { body = JSON.parse(event.isBase64Encoded ? Buffer.from(event.body, 'base64').toString() : event.body || '{}'); }
    catch { return json(400, { error: 'bad body' }); }
  }

  if (method === 'GET' && path === '/') return html(readFileSync(new URL('./page.html', import.meta.url), 'utf8'));
  if (method === 'GET' && path === '/t3.mjs') {
    return { statusCode: 200, headers: { 'content-type': 'text/javascript' }, body: readFileSync(new URL('./t3.mjs', import.meta.url), 'utf8') };
  }

  const rm = /^\/r\/([a-f0-9]{32})$/.exec(path);
  if (method === 'GET' && rm) {
    const rec = await getItem(`REPORT#${rm[1]}`, 'META');
    return rec ? html(reportPage(rec, base)) : html('<p>No such record.</p>', 404);
  }
  const am = /^\/a\/([a-f0-9]{32})\/([a-z0-9.-]+)$/.exec(path);
  if (method === 'GET' && am) {
    const { s3, s } = await aws();
    try {
      const o = await s3.send(new s.GetObjectCommand({ Bucket: BUCKET, Key: `reports/${am[1]}/${am[2]}` }));
      return { statusCode: 200, isBase64Encoded: true, headers: { 'content-type': o.ContentType, 'cache-control': 'private, max-age=86400' },
        body: Buffer.from(await o.Body.transformToByteArray()).toString('base64') };
    } catch { return json(404, { error: 'not found' }); }
  }

  const code = q.c || body.c;
  const test = await testFor(code);
  if (!test) return json(404, { error: 'This link is not valid.' });

  if (path === '/api/test') {
    return json(200, { site: test.site, state: test.state, alarms: test.alarms, done: !!test.reportId,
      report: test.reportId ? `${base}/r/${test.reportId}` : null, links: await links(test.unit), now: Date.now() });
  }
  if (test.reportId) return json(409, { error: 'This test has already been recorded.', report: `${base}/r/${test.reportId}` });

  if (method === 'POST' && path === '/api/start') {
    const via = await command(test.unit, 'TESTMODE 20');
    return via ? json(200, { via, now: Date.now() }) : json(503, { error: 'The unit is offline.' });
  }
  if (method === 'POST' && path === '/api/trigger') {
    if ((test.triggers || 0) >= MAX_TRIGGERS) return json(429, { error: 'Remote test already run the maximum number of times for this link.' });
    test.triggers = (test.triggers || 0) + 1;
    await putItem(`CODE#${code}`, 'META', test);
    const now = Date.now();
    const via = await command(test.unit, `ALARMTEST ${PRESS_SECONDS}`);
    return via ? json(200, { via, since: now }) : json(503, { error: 'The unit is offline.' });
  }
  if (method === 'POST' && path === '/api/step') return json(200, { since: Date.now() });
  if (method === 'POST' && path === '/api/upload') {
    if (!test.pendingId) { test.pendingId = randomBytes(16).toString('hex'); test.uploads = 0; }
    if (test.uploads >= 10) return json(429, { error: 'Too many uploads for this link.' });
    test.uploads++;
    await putItem(`CODE#${code}`, 'META', test);
    const ext = /mp4|aac|m4a/.test(body.type || '') ? 'm4a' : /webm/.test(body.type || '') ? 'webm' : 'bin';
    const key = `reports/${test.pendingId}/recording-${test.uploads}.${ext}`;
    const url = presignPut({ bucket: BUCKET, key, region: process.env.AWS_REGION, accessKeyId: process.env.AWS_ACCESS_KEY_ID,
      secretAccessKey: process.env.AWS_SECRET_ACCESS_KEY, sessionToken: process.env.AWS_SESSION_TOKEN });
    return json(200, { url, key });
  }
  if (method === 'GET' && path === '/api/events') {
    const since = Number(q.since) || Date.now() - 60000;
    return json(200, { events: await unitEvents(test.unit, since) });
  }
  if (method === 'POST' && path === '/api/report') {
    const id = test.pendingId || randomBytes(16).toString('hex');
    const steps = [];
    let n = 0;
    for (const st of (body.steps || []).slice(0, 20)) {
      n++;
      const audio = await putFile(`reports/${id}/step${n}-audio.${/mp4|aac|m4a/.test(st.audio || '') ? 'm4a' : 'webm'}`, st.audio);
      const photo = await putFile(`reports/${id}/step${n}-photo.jpg`, st.photo);
      const unit = st.since ? (await unitEvents(test.unit, st.since)).filter((e) => e.at <= (st.endedAt || Date.now()) + 5000) : [];
      steps.push({ name: String(st.name || '').slice(0, 60), kind: st.kind, heard: !!st.heard, pattern: st.pattern || null, secondsToSound: st.secondsToSound ?? null,
        trace: Array.isArray(st.trace) ? st.trace.slice(0, 1200).map(Number) : null,
        cleaned: st.cleaned ?? null, at: st.at, unit, audio, photo });
    }
    // Recordings were uploaded straight to storage; keep only keys this link was given.
    const recordings = (body.recordings || []).filter((r) => typeof r.key === 'string' && r.key.startsWith(`reports/${id}/recording-`))
      .slice(0, 10).map((r) => ({ key: r.key, startedAt: Number(r.startedAt) || null }));
    const l = await links(test.unit);
    const rec = { recordings, recordingStartedAt: body.recordingStartedAt || null, id, code, unit: test.unit, site: test.site, state: test.state, path: l.wifi ? 'wifi' : l['4g'] ? '4g' : null,
      finishedAt: Date.now(), steps, tester: test.contact || null };
    await putItem(`REPORT#${id}`, 'META', rec);
    test.reportId = id;
    await putItem(`CODE#${code}`, 'META', test);
    const url = `${base}/r/${id}`;
    const all = steps.every((s) => s.heard);
    await telegram(`📋 ${test.unit}: inspection recorded, ${all ? 'all passed' : 'SOMETHING FAILED'} (${steps.length} steps)\n${url}`).catch((e) => console.error('telegram', e));
    return json(200, { url });
  }
  return json(404, { error: 'not found' });
};
