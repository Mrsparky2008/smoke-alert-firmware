// RF characterisation: record what one of our alarms puts on air for one event,
// labelled, so captures from different events can be compared side by side.
//
//   node rf/capture.mjs --label emerald-test --freq 433.92M --seconds 40
//   node rf/capture.mjs --label emerald-interconnect --trigger relay --relay-seconds 5
//
// Each run makes rf/captures/<timestamp>-<label>/ holding:
//   g###_*.cu8     every burst rtl_433 saw, raw IQ (open in URH or replay with -r)
//   *.analysis.txt rtl_433 -A pulse analysis of each burst (timings, guessed coding, bits)
//   decoded.jsonl  anything rtl_433's built-in decoders already recognise
//   meta.json      label, frequency, when the trigger happened, notes
//
// --trigger manual  (default) you press the button / do the thing yourself during the window
// --trigger relay   pulses SR-201 channel 1 through the bench-relay bridge (must be running
//                   on this PC) after --preroll seconds, so the timestamp of the trigger is exact
//
// Needs an RTL-SDR on the WinUSB driver (Zadig, once). Nothing here transmits.

import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const args = Object.fromEntries(process.argv.slice(2).join(' ').split('--').filter(Boolean)
  .map(s => { const [k, ...v] = s.trim().split(/\s+/); return [k, v.join(' ') || true]; }));

const label = String(args.label || 'unlabelled').replace(/[^\w.-]+/g, '-');
const freq = args.freq || '433.92M';
const rate = args.rate || '1024k';
const seconds = +(args.seconds || 40);
const trigger = args.trigger || 'manual';
const preroll = +(args.preroll || 5);
const relayCh = +(args.channel || 1);
const relaySeconds = +(args['relay-seconds'] || 5);
const bridge = args.bridge || 'http://127.0.0.1:8722';
const rtl = args.rtl || 'C:/Users/ssuka/Documents/sniffer-tools/rtl_433/rtl_433_64bit_static.exe';

const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
const dir = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1')), 'captures', `${stamp}-${label}`);
fs.mkdirSync(dir, { recursive: true });

const meta = { label, freq, rate, seconds, trigger, started: new Date().toISOString(), notes: args.notes || '', events: [] };
const mark = (what) => { meta.events.push({ at: new Date().toISOString(), what }); console.log(`[${new Date().toLocaleTimeString()}] ${what}`); };

const rx = spawn(rtl, [
  '-f', freq, '-s', rate,
  ...(args.gain ? ['-g', String(args.gain)] : []),   // dB; keep low on the bench or a close alarm overloads it
  '-S', 'all',                 // save every detected burst as .cu8
  '-M', 'time:iso:usec', '-M', 'level', '-M', 'protocol',
  '-F', 'json:decoded.jsonl', '-F', 'log',
  '-T', String(seconds),
], { cwd: dir, stdio: ['ignore', 'inherit', 'inherit'] });
mark(`listening on ${freq} for ${seconds}s`);

if (trigger === 'relay') {
  setTimeout(async () => {
    try {
      const r = await fetch(`${bridge}/api/relay`, { method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ ch: relayCh, on: true, seconds: relaySeconds }) });
      mark(`relay ${relayCh} pulsed ${relaySeconds}s (HTTP ${r.status})`);
    } catch (e) { mark(`relay call failed: ${e.message} (is bench-relay.mjs running?)`); }
  }, preroll * 1000);
} else {
  mark(`do the event now (${label})`);
}

rx.on('exit', code => {
  mark(`rtl_433 exited ${code}`);
  const bursts = fs.readdirSync(dir).filter(f => f.endsWith('.cu8')).sort();
  for (const f of bursts) {
    const a = spawnSync(rtl, ['-r', f, '-A'], { cwd: dir, encoding: 'utf8' });
    fs.writeFileSync(path.join(dir, f.replace(/\.cu8$/, '.analysis.txt')), (a.stdout || '') + (a.stderr || ''));
  }
  meta.bursts = bursts.length;
  meta.finished = new Date().toISOString();
  fs.writeFileSync(path.join(dir, 'meta.json'), JSON.stringify(meta, null, 2));
  console.log(`\n${bursts.length} burst(s) saved in ${dir}`);
});
