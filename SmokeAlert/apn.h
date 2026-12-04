// The APN: the carrier's gateway name. Wrong APN = signal and texts, but no data.
//
// The board works it out itself, so any SIM works when it goes in:
//   1. A SIM it has seen before (same ICCID) uses the APN that worked last time.
//   2. A new SIM is left alone first: most carriers hand out the APN themselves.
//   3. If there is signal but no data bearer for APN_HUNT_AFTER_MS, it tries each APN below in turn,
//      keeps the first that gets an IP address, and remembers it against that SIM.
//   4. "APN <name>" over data sets one by hand and stops the guessing; "APN AUTO" goes back to guessing.
// Checking for an IP address (AT+CGPADDR) is a question to the modem: no data is used finding the APN.
// Never runs during an alarm, a test, the OFFLINE drill or a modem reboot.

const char *APN_CANDIDATES[] = {
  "",                    // the carrier decides (the current SIM works this way)
  "sensor.net",          // 1NCE (what our 1NCE portal shows, 18 Nov 2026)
  "iot.1nce.net",        // 1NCE, older accounts
  "simbase",             // Simbase (to confirm with the first SIM)
  "telstra.internet",    // Telstra
  "telstra.m2m",         // Telstra M2M/IoT plans
  "yesinternet",         // Optus
  "live.vodafone.com",   // Vodafone AU
};
const int APN_COUNT = sizeof(APN_CANDIDATES) / sizeof(APN_CANDIDATES[0]);
const uint32_t APN_HUNT_AFTER_MS = 120000;   // signal but no data for 2 min before guessing
const uint32_t APN_WAIT_MS = 45000;          // per candidate: time to attach and get an address
const uint32_t APN_RETRY_MS = 1800000;       // nothing worked: try the list again in 30 min

String simIccid = "";
bool apnHunting = false;
int apnIdx = 0;
uint32_t apnTryUntil = 0, apnLastCheck = 0, apnNoBearerSince = 0, apnGaveUpAt = 0;

String readIccid() {
  String q = at("AT+CICCID", "OK", 2000);
  int i = q.indexOf("+ICCID:"); if (i < 0) return "";
  String s = q.substring(i + 7, q.indexOf('\r', i)); s.trim(); return s;
}

// Has the data bearer got an IP address? Asks the modem only: nothing goes over the air.
bool bearerUp() {
  if (!netRegistered()) return false;
  String r = at("AT+CGPADDR=1", "OK", 2000);
  int i = r.indexOf("+CGPADDR:"); if (i < 0) return false;
  int c = r.indexOf(',', i); if (c < 0) return false;
  String ip = r.substring(c + 1, r.indexOf('\r', c)); ip.replace("\"", ""); ip.trim();
  return ip.length() >= 7 && ip != "0.0.0.0";
}

// Set the APN and make the modem attach again with it.
void apnApply(const String &apn) {
  Serial.println("APN: trying \"" + apn + "\"");
  at("AT+CGDCONT=1,\"IP\",\"" + apn + "\"");
  at("AT+CFUN=0", "OK", 10000);
  delay(500);
  at("AT+CFUN=1", "OK", 10000);
  mqttUp = false;
}

String apnDescribe() {
  if (!prefs.isKey("apn")) return "carrier default (not yet confirmed)";
  String a = prefs.getString("apn", "");
  return (a.length() ? a : String("carrier default")) + (prefs.getBool("apnFixed", false) ? " (set by hand)" : " (found automatically)");
}

// After the modem (re)starts: a new SIM forgets the last one's APN; a known SIM gets its APN back.
void apnBoot() {
  simIccid = readIccid();
  if (!simIccid.length()) return;                       // no SIM: nothing to do
  if (prefs.getString("apnIccid", "") != simIccid) {
    Serial.println("APN: new SIM " + simIccid + ", carrier default first");
    prefs.remove("apn"); prefs.putBool("apnFixed", false); prefs.putString("apnIccid", simIccid);
    apnGaveUpAt = 0;
    return;
  }
  if (!prefs.isKey("apn")) return;
  String want = prefs.getString("apn", "");
  String have = at("AT+CGDCONT?", "OK", 2000);
  int i = have.indexOf("+CGDCONT: 1,"); String cur = "";
  if (i >= 0) { int a = have.indexOf('"', have.indexOf(',', i + 12) + 1); int b = have.indexOf('"', a + 1); if (a >= 0 && b > a) cur = have.substring(a + 1, b); }
  if (cur != want) apnApply(want);
}

void apnFound(const String &apn) {
  apnHunting = false; apnNoBearerSince = 0; apnGaveUpAt = 0;
  prefs.putString("apn", apn); prefs.putString("apnIccid", simIccid);
  Serial.println("APN: \"" + apn + "\" works, saved for SIM " + simIccid);
  publishEvent("apn", "4G data working with APN " + (apn.length() ? apn : String("carrier default")) + ", found automatically for SIM " + simIccid + ".");
  mqttLastTry = 0;   // connect now
}

// Called from loop(). Cheap when the 4G is up: returns straight away.
void apnService(uint32_t now) {
  if (mqttUp || alarmActive || testState != TEST_IDLE || offlineUntil || modemInitAt) {
    if (apnHunting) { apnHunting = false; Serial.println("APN: search paused"); }
    apnNoBearerSince = 0; return;
  }
  if (prefs.getBool("apnFixed", false) || !simIccid.length()) return;
  if (now - apnLastCheck < (apnHunting ? 3000UL : 30000UL)) return;
  apnLastCheck = now;

  if (apnHunting) {
    if (bearerUp()) { apnFound(APN_CANDIDATES[apnIdx]); return; }
    if ((int32_t)(now - apnTryUntil) < 0) return;
    if (++apnIdx >= APN_COUNT) {
      apnHunting = false; apnGaveUpAt = now; apnNoBearerSince = 0;
      apnApply(prefs.isKey("apn") ? prefs.getString("apn", "") : String(""));
      Serial.println("APN: none of the known APNs gave data; trying again in 30 min");
      publishEvent("apn", "4G has signal but no data with any known APN (SIM " + simIccid + "). Set it with APN <name>.");
      return;
    }
    apnApply(APN_CANDIDATES[apnIdx]); apnTryUntil = now + APN_WAIT_MS; return;
  }

  if (apnGaveUpAt && now - apnGaveUpAt < APN_RETRY_MS) return;
  if (lastCsq == 99 || lastCsq < 0) { apnNoBearerSince = 0; return; }   // no signal: not an APN problem
  if (bearerUp()) { apnNoBearerSince = 0; if (!prefs.isKey("apn")) prefs.putString("apn", ""); return; }   // data path fine
  if (!apnNoBearerSince) { apnNoBearerSince = now; return; }
  if (now - apnNoBearerSince < APN_HUNT_AFTER_MS) return;
  Serial.println("APN: signal but no data for 2 min, trying the known APNs");
  apnHunting = true; apnIdx = 0;
  apnApply(APN_CANDIDATES[0]); apnTryUntil = now + APN_WAIT_MS;
}

// APN            -> what it is using
// APN AUTO       -> forget, find it again
// APN <name>     -> use this one, stop guessing
String apnCommand(const String &arg) {
  String a = arg; a.trim();
  if (!a.length()) return "APN " + apnDescribe() + ", SIM " + (simIccid.length() ? simIccid : String("none")) + ".";
  String up = a; up.toUpperCase();
  if (up == "AUTO") {
    prefs.remove("apn"); prefs.putBool("apnFixed", false); apnGaveUpAt = 0; apnNoBearerSince = 0;
    return "APN back to automatic. It finds one by itself if the 4G has no data.";
  }
  if (a.length() > 62 || a.indexOf('"') >= 0) return "APN not saved: too long or has a quote in it.";
  prefs.putString("apn", a); prefs.putBool("apnFixed", true); prefs.putString("apnIccid", simIccid);
  apnHunting = false;
  return "APN set to " + a + ". The 4G reconnects with it now (about a minute).";
}
