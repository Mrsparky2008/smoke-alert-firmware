/*
  Mr Sparky Smoke Alert 4G - bench/trial firmware
  Board: LILYGO T-A7670SA R2 (no GPS). Arduino board: "ESP32 Wrover Module".

  Inputs
    GPIO32  smoke alarm isolation relay, C -> GND, NO -> GPIO32 (+10k pull-up to 3V3).
            Closed (LOW) = alarm.
    GPIO39  5V sense: VBUS -> 10k -> GPIO39 -> 20k -> GND. About 3.3V with mains on.
    GPIO35  board battery sense (on the board, 2:1 divider).

  Output
    GPIO21  remote test: GPIO21 -> 220R -> 4N25 pin 1, pin 2 -> GND.
            4N25 pin 5 -> TEST button +, pin 4 -> TEST button -.
            HIGH = button pressed.
            TODO rev G (PCB, not this prototype; DESIGN.md 8c): IO21 -> 100R -> gate of Q3 (N-MOSFET, 100k
            pull-down at the gate), Q3 switches the input of PS1 (isolated MDS01L-05N), whose output drives the
            interconnect through D3 + R5. HIGH = test on. Drive IO21 LOW at boot and to end a test (never INPUT).

  SMS commands (text the board):
    STATUS          alarm, mains, battery, signal, uptime
    LIST            saved numbers
    TEST            sends a test alert to every saved number (no siren)
    TESTMODE [min]  admin only: an inspection is on, alarms sounding are logged as "heard", no alert (0 = off)
    USAGE           admin only: data used per link since the last USAGE, then resets
    WIFIOFF [min]   admin only: bench drill, the Wi-Fi link off, back by itself
    ALARMTEST [s]   admin only: drives the alarm's interconnect (3s, or s seconds up to 30), replies SIGNAL OK or FAIL
                    (SIGNAL OK = the signal reached the line; the board can't hear the siren, so a person confirms it)
                    TODO rev G: the "sounded after N s" time includes PS1's cold start (bench item, DESIGN.md 8c);
                    in a blackout the test works only if PS1's input rail stays up (5V_IN decision, open)
    PING            replies PONG
    ADD 04xxxxxxxx  admin only, add a number
    DEL 04xxxxxxxx  admin only, remove a number

  Set ADMIN_NUMBER and SITE_NAME below before uploading.
*/
#include <Arduino.h>
#include <Preferences.h>

// Sound detection with an INMP441 I2S mic (see mic.h). Set to 0 if no mic is fitted.
#define USE_MIC 0   // no INMP441 fitted on the bench board yet; 1 once it is
#if USE_MIC
#include "mic.h"
#endif

// ---------- data link (AWS IoT Core over 4G) ----------
// DESIGN.md section 4: the unit reports over data and AWS decides who is told.
// USE_MQTT sends every event to smokealert/<unit>/events and keeps the device shadow
// current; commands arrive on smokealert/<unit>/cmd. SMS_ALERTS 0 = data only, which is
// how the unit behaves on a data-only IoT SIM. SMS commands still work if the SIM has SMS.
#define USE_MQTT   1
#define SMS_ALERTS 0
#if USE_MQTT
#include "secrets.h"   // generated from certs/, gitignored: holds the unit's private key
#endif
const uint32_t MQTT_RETRY_MS  = 60000;   // reconnect attempt interval while the link is down
// Keepalive: the unit must hold the link open (mobile networks block incoming connections,
// so AWS can only push commands down a link the unit keeps alive) and AWS flags a silent
// unit as offline after 1.5 x this. Must stay below the carrier's idle-connection timeout.
// 4G is SIM data, so it runs bare bones all the time: 18 min (AWS allows 20). Each ping is ~200 bytes,
// ~0.5 MB a month; at 5 min it was ~1.7 MB. AWS calls a silent unit offline after 1.5 x this (27 min);
// with Wi-Fi up, the Wi-Fi link (60 s) shows a dead unit in about 2 min. Kept fixed whether or not Wi-Fi
// is up: changing it means reconnecting, a ~6 KB handshake each time.
// The old 30-minute shadow round trip (LINKCHECK) is gone: the keep-alive proves the link both ways,
// and the once-a-minute signal check catches a lost antenna or signal.
const int      MQTT_KEEPALIVE_S = 1080;
const int      WIFI_KEEPALIVE_S = 60;      // Wi-Fi costs nothing: keep it chatty
const uint32_t STATUS_EVERY_MS = 6UL * 3600 * 1000;   // status on 4G alone: every 6 h
const uint32_t STATUS_WIFI_MS  = 1UL * 3600 * 1000;   // status while Wi-Fi is up (Wi-Fi only, free): hourly

// ---------- settings ----------
const char *ADMIN_NUMBER = "+61482088976";  // bench: Frankie (Twilio), which logs and never replies. Blank = log over USB, text nobody.
                                // The first boot saves it to flash: flash with --erase after changing it.
const char *SITE_NAME    = "Bench test";    // goes at the start of every alert
// Say what is actually fitted. Unwired, IO39 reads 0 V ("mains OFF") and the battery input
// reads the charger's 4.2 V with no cell in, so both would report nonsense.
const bool MAINS_SENSE_FITTED = false;   // VBUS -> 10k -> IO39 -> 20k -> GND wired?
const bool BATTERY_FITTED     = false;   // 18650 in the holder?

const uint32_t HEARTBEAT_MS     = 7UL * 24 * 3600 * 1000;  // weekly "I'm alive", admin only
const uint32_t ALARM_DEBOUNCE   = 300;     // ms the relay must stay changed
const uint32_t MAINS_DEBOUNCE   = 5000;    // ms the 5V must stay changed
const int      MAINS_ON_MV      = 1500;    // GPIO39 above this = mains on. Opto board divides VBUS by 2: ~2.5 V on
                                           // mains (~2.3 V if D2 is fitted), 0 V on battery. 1.5 V sits clear of both.
const int      BATT_LOW_MV      = 3400;    // low battery alert
const int      BATT_OK_MV       = 3700;    // re-arm the low battery alert
const int      BATT_GONE_MV     = 2500;    // below this the cell is switched off, unplugged or dead: reported even on mains
const int      MAX_NUMBERS      = 8;
const int      SMS_PER_HOUR     = 12;     // cap on everything except an alarm activation, so a bug can't drain the credit

// remote test (ALARMTEST)
const uint32_t TEST_PRESS_MS    = 3000;    // how long the button is held, like a finger
const uint32_t TEST_PRESS_MAX_MS = 30000;   // longest press ALARMTEST <seconds> may ask for
uint32_t testPressMs = TEST_PRESS_MS;
const uint32_t TEST_WAIT_MS     = 15000;   // no alarm within this = FAIL
const uint32_t TEST_QUIET_MAX_MS = 60000;  // still sounding this long after a test = treat as real

// ---------- LILYGO T-A7670 pins (from LilyGO's utilities.h) ----------
#define MODEM_TX_PIN        26
#define MODEM_RX_PIN        27
#define MODEM_DTR_PIN       25
#define BOARD_PWRKEY_PIN    4
#define BOARD_POWERON_PIN   12
#define MODEM_RESET_PIN     5
#define MODEM_RESET_LEVEL   HIGH
#define BOARD_BAT_ADC_PIN   35

#define ALARM_PIN   32
#define MAINS_PIN   39
#define TEST_PIN    21

HardwareSerial &modem = Serial1;
Preferences prefs;

String numbers[MAX_NUMBERS];
int numberCount = 0;

bool alarmActive = false, alarmRaw = false;
uint32_t alarmChangedAt = 0;
bool mainsOn = true, mainsRaw = true;
uint32_t mainsChangedAt = 0;
bool battLowSent = false;
bool battGoneSent = false;
uint32_t lastHeartbeat = 0;
String lineBuf;

// A test is IDLE, RUNNING (button pressed / waiting for the siren) or SETTLING
// (passed, waiting for the alarm to stop). Alerts are held back outside IDLE so
// a test doesn't text everyone "SMOKE ALARM ACTIVATED".
enum TestState { TEST_IDLE, TEST_RUNNING, TEST_SETTLING };
TestState testState = TEST_IDLE;
uint32_t testStartedAt = 0;
uint32_t testSoundedAt = 0;   // ms into the test when the alarm came on, 0 = not yet
bool testPressed = false;
String testBy;

// ---------- numbers ----------
String normalise(String n) {
  n.trim();
  n.replace(" ", "");
  if (n.startsWith("0") && n.length() == 10) n = "+61" + n.substring(1);
  if (n.startsWith("61") && n.length() == 11) n = "+" + n;
  return n;
}

void saveNumbers() {
  prefs.putInt("count", numberCount);
  for (int i = 0; i < numberCount; i++) prefs.putString(("n" + String(i)).c_str(), numbers[i]);
}

void loadNumbers() {
  numberCount = prefs.getInt("count", 0);
  for (int i = 0; i < numberCount && i < MAX_NUMBERS; i++)
    numbers[i] = prefs.getString(("n" + String(i)).c_str(), "");
  if (numberCount == 0) {  // first boot: admin is the first number
    numbers[0] = normalise(ADMIN_NUMBER);
    numberCount = 1;
    saveNumbers();
  }
}

int findNumber(const String &n) {
  for (int i = 0; i < numberCount; i++) if (numbers[i] == n) return i;
  return -1;
}

// ---------- modem ----------
// A command from AWS can arrive at any moment, including while we're in the middle of
// another AT exchange (publishing a reply, say). Those bytes then land in that command's
// response instead of reaching pollModem(), and were being thrown away: on 13 Nov a
// remote test sent over 4G a second after TESTMODE simply never ran. So every stretch of
// modem output is scanned for incoming MQTT messages, and they're queued for loop().
extern bool mqttUp;
String pendingCmds[4]; int pendingN = 0;
void scanUrcs(const String &t) {
  int i = 0;
  while ((i = t.indexOf("+CMQTTRXPAYLOAD:", i)) >= 0) {
    int comma = t.indexOf(',', i), eol = t.indexOf('\n', i);
    if (comma < 0 || eol < 0) break;
    int len = t.substring(comma + 1, eol).toInt();
    String payload = t.substring(eol + 1, eol + 1 + len);
    if ((int)payload.length() == len && len > 0 && pendingN < 4) { pendingCmds[pendingN++] = payload; Serial.println("Queued command caught mid-exchange: " + payload); }
    i = eol + 1;
  }
  if (t.indexOf("+CMQTTCONNLOST") >= 0 || t.indexOf("+CMQTTNONET") >= 0) mqttUp = false;
}

// Sends a command and waits for `expect` (or ERROR). Returns everything received.
String at(const String &cmd, const char *expect = "OK", uint32_t timeout = 2000) {
  String early;
  while (modem.available()) early += (char)modem.read();
  if (early.length()) scanUrcs(early);
  modem.print(cmd);
  modem.print("\r");
  String resp;
  uint32_t start = millis();
  while (millis() - start < timeout) {
    while (modem.available()) resp += (char)modem.read();
    if (resp.indexOf(expect) >= 0 || resp.indexOf("ERROR") >= 0) break;
    delay(5);
  }
  scanUrcs(resp);
  Serial.print("> "); Serial.println(cmd);
  Serial.print(resp);
  return resp;
}

void modemPowerOn() {
  pinMode(BOARD_POWERON_PIN, OUTPUT);
  digitalWrite(BOARD_POWERON_PIN, HIGH);

  pinMode(MODEM_RESET_PIN, OUTPUT);
  digitalWrite(MODEM_RESET_PIN, !MODEM_RESET_LEVEL); delay(100);
  digitalWrite(MODEM_RESET_PIN, MODEM_RESET_LEVEL);  delay(2600);
  digitalWrite(MODEM_RESET_PIN, !MODEM_RESET_LEVEL);

  pinMode(MODEM_DTR_PIN, OUTPUT);
  digitalWrite(MODEM_DTR_PIN, LOW);  // keep the modem awake

  pinMode(BOARD_PWRKEY_PIN, OUTPUT);
  digitalWrite(BOARD_PWRKEY_PIN, LOW);  delay(100);
  digitalWrite(BOARD_PWRKEY_PIN, HIGH); delay(100);
  digitalWrite(BOARD_PWRKEY_PIN, LOW);
}

bool modemInit() {
  for (int i = 0; i < 30; i++) {           // up to ~30 s to boot
    if (at("AT", "OK", 1000).indexOf("OK") >= 0) break;
    if (i == 29) return false;
  }
  at("ATE0");
  at("AT+CGMM");                           // should report A7670SA-LASC
  at("AT+CPIN?", "READY", 5000);
  at("AT+CMGF=1");                         // SMS text mode
  at("AT+CSCS=\"GSM\"");
  at("AT+CNMI=2,2,0,0,0");                 // push incoming SMS straight to us
  at("AT+CMGD=1,4", "OK", 5000);           // clear the SIM's SMS store
  for (int i = 0; i < 60; i++) {           // wait up to ~2 min for the network
    String r = at("AT+CREG?", "OK", 1000);
    // 1/5 = registered (home/roaming); 6/7 = registered for SMS only, which is what a
    // 4G prepaid SIM reports on the A7670 and is all the alerts need
    if (r.indexOf(",1") >= 0 || r.indexOf(",5") >= 0 || r.indexOf(",6") >= 0 || r.indexOf(",7") >= 0) return true;
    delay(1000);
  }
  return true;  // carry on; SMS will retry
}

uint32_t smsWindowStart = 0; int smsInWindow = 0;
bool sendSms(const String &to, const String &text, bool urgent = false) {
  if (millis() - smsWindowStart > 3600000UL) { smsWindowStart = millis(); smsInWindow = 0; }
  if (!urgent && smsInWindow >= SMS_PER_HOUR) {
    Serial.println("SMS HELD (hourly cap): " + text);
    return false;
  }
  smsInWindow++;
  if (to.length() < 4) {  // no number set (bench build with ADMIN_NUMBER blank): log only, never dial
    Serial.println("SMS NOT SENT (no number set): " + text);
    return false;
  }
  for (int attempt = 0; attempt < 3; attempt++) {
    String r = at("AT+CMGS=\"" + to + "\"", ">", 5000);
    if (r.indexOf(">") >= 0) {
      modem.print(text);
      modem.write(0x1A);
      String resp;
      uint32_t start = millis();
      while (millis() - start < 60000) {
        while (modem.available()) resp += (char)modem.read();
        if (resp.indexOf("+CMGS") >= 0) { Serial.println("SMS sent to " + to); return true; }
        if (resp.indexOf("ERROR") >= 0) break;
        delay(10);
      }
    } else {
      modem.write(0x1B);  // cancel a half-open prompt
    }
    delay(3000);
  }
  Serial.println("SMS FAILED to " + to);
  return false;
}

bool publishEvent(const String &type, const String &text);   // below, in the data link section

// type: alarm | cleared | test | mains | battery | started | status | reply
// An alarm that could not get out over data or text is kept, and sent the moment the link is back.
bool alarmUndelivered = false; uint32_t alarmUndeliveredAt = 0;
void alertAll(const String &type, const String &text) {
  String msg = String(SITE_NAME) + ": " + text;
  bool sent = publishEvent(type, text);
  bool delivered = sent;
#if SMS_ALERTS
  sent = false;   // send the texts as well
#endif
  if (sent) return;
  // Data link down (or SMS alerts on): fall back to texting the saved numbers.
  bool urgent = type == "alarm";  // a real alarm is never held by the cap
  for (int i = 0; i < numberCount; i++) delivered = sendSms(numbers[i], msg, urgent) || delivered;
  if (urgent && !delivered && !alarmUndelivered) { alarmUndelivered = true; alarmUndeliveredAt = millis(); Serial.println("ALARM NOT DELIVERED: kept until the link is back"); }
}

// A reply to whoever asked: over data if the command came over data, else by text.
void reply(const String &to, const String &text) {
  if (to == "mqtt") { if (!publishEvent("reply", text)) Serial.println("REPLY LOST (link down): " + text); }
  else sendSms(to, text);
}

// ---------- data link: AWS IoT Core over the modem's own MQTT + TLS ----------
// The A7670 does TLS itself: the certificates are written to its file system, then
// CMQTT* commands connect, publish and subscribe. Nothing here blocks for long except
// connecting, which only runs at start-up and when the link has dropped.
bool mqttUp = false;
// Data used, per link, since the last USAGE command: what goes over the air at the
// application level (topic + payload). Wire bytes add TLS/TCP/IP overhead, see USAGE.
struct LinkUse { uint32_t outMsgs, outBytes, inMsgs, inBytes; };
LinkUse use4g = {}, useWifi = {};
uint32_t usageSince = 0;
uint32_t mqttLastTry = 0, lastStatusAt = 0, lastLinkCheck = 0;
// Recovery. Retrying only the MQTT connect never re-reads the SIM or re-joins the network, so a
// unit that lost its SIM or its tower stayed offline until someone cut the power (bench, 17 Nov:
// SIM out and back in, red network light dark, 4G never came back). After a few failed
// connects the modem is rebooted outright, then less and less often while it stays down.
bool tlsReady = false;                // the modem's TLS settings; lost when the modem reboots
int mqttFails = 0, modemRecoveries = 0, costlyFails = 0;
uint32_t modemInitAt = 0;             // millis() when a rebooted modem is due its short re-init
const int MQTT_FAILS_BEFORE_RESET = 3;
const uint32_t MODEM_BOOT_MS = 20000;
// Signal, read once a minute. Without its antenna the modem never says the link is gone (bench, 17 Nov:
// found 2 min later only because the 30-minute link check happened to run), so a minute of "no signal"
// counts as 4G lost, and a signal coming back means reconnect now rather than at the next retry.
// The readings are summed up and sent with each 6-hourly status, for the portal's connection history.
const uint32_t SIGNAL_POLL_MS = 60000;
const int SIGNAL_WEAK_CSQ = 10;       // the workshop floor (-93 dBm)
uint32_t lastSigPoll = 0; int lastCsq = -1, noSigStreak = 0;
int sigMin = 99, sigN = 0, sigNone = 0, sigWeak = 0, restartsSinceReport = 0, dropsSinceReport = 0; uint32_t sigSum = 0;
String lostWhy = "";
uint32_t offlineUntil = 0;
uint32_t testModeUntil = 0;  // TESTMODE <min>: an inspection is on, alarms sounding are the test
uint32_t wifiOffUntil = 0;   // WIFIOFF <min>: bench drill, the Wi-Fi link off until then   // bench: OFFLINE <min> puts the modem in flight mode until then

String jsonEsc(const String &v) {
  String o; o.reserve(v.length() + 8);
  for (size_t i = 0; i < v.length(); i++) { char c = v[i]; if (c == '"' || c == 0x5C) o += (char)0x5C; if (c >= 32) o += c; }   // 0x5C = backslash
  return o;
}

#if USE_MQTT
// AT command that answers with '>' and then takes `data` (cert files, topics, payloads).
bool atData(const String &cmd, const String &data, const char *expect = "OK", uint32_t timeout = 5000) {
  String r = at(cmd, ">", 5000);
  if (r.indexOf(">") < 0) return false;
  modem.print(data);
  String resp; uint32_t start = millis();
  while (millis() - start < timeout) {
    while (modem.available()) resp += (char)modem.read();
    if (resp.indexOf(expect) >= 0) { scanUrcs(resp); return true; }
    if (resp.indexOf("ERROR") >= 0) break;
    delay(5);
  }
  scanUrcs(resp);
  Serial.println("atData failed: " + cmd + " -> " + resp);
  return false;
}

bool certDown(const char *name, const char *pem) {
  return atData(String("AT+CCERTDOWN=\"") + name + "\"," + String(strlen(pem)), pem);
}

bool mqttConnect() {
  mqttLastTry = millis();
  if (!tlsReady) {
    if (!certDown("ca.pem", IOT_CA) || !certDown("cert.pem", IOT_CERT) || !certDown("key.pem", IOT_KEY)) { mqttFails++; return false; }
    at("AT+CSSLCFG=\"sslversion\",0,4");          // TLS 1.2
    at("AT+CSSLCFG=\"authmode\",0,2");            // check the server, show our certificate
    at("AT+CSSLCFG=\"cacert\",0,\"ca.pem\"");
    at("AT+CSSLCFG=\"clientcert\",0,\"cert.pem\"");
    at("AT+CSSLCFG=\"clientkey\",0,\"key.pem\"");
    at("AT+CSSLCFG=\"enableSNI\",0,1");
    at("AT+CSSLCFG=\"ignorelocaltime\",0,1");     // no reliable clock before the network gives one
    tlsReady = true;
  }
  at("AT+CMQTTDISC=0,60", "OK", 3000);           // tidy any half-open session from before
  at("AT+CMQTTREL=0");
  at("AT+CMQTTSTOP", "OK", 3000);
  at("AT+CMQTTSTART", "+CMQTTSTART:", 10000);
  at(String("AT+CMQTTACCQ=0,\"") + UNIT_ID + "\",1");   // 1 = over TLS
  at("AT+CMQTTSSLCFG=0,0");
  String r = at(String("AT+CMQTTCONNECT=0,\"tcp://") + IOT_ENDPOINT + ":8883\"," + String(MQTT_KEEPALIVE_S) + ",1", "+CMQTTCONNECT:", 30000);
  mqttUp = r.indexOf("+CMQTTCONNECT: 0,0") >= 0;
  if (!mqttUp) { mqttFails++; Serial.println("MQTT connect failed (" + String(mqttFails) + " in a row)"); return false; }
  mqttFails = 0; modemRecoveries = 0;
  String cmdTopic = String("smokealert/") + UNIT_ID + "/cmd";
  if (atData("AT+CMQTTSUBTOPIC=0," + String(cmdTopic.length()) + ",1", cmdTopic)) at("AT+CMQTTSUB=0", "+CMQTTSUB:", 10000);
  Serial.println("MQTT connected to AWS IoT as " + String(UNIT_ID));
  return true;
}

// Reboot the modem so it reads the SIM and joins the network from scratch. Non-blocking: the
// short re-init runs from loop() once it has had time to boot, so the alarm input is never
// left unwatched for long.
void modemRecover() {
  modemRecoveries++; restartsSinceReport++;
  Serial.println("4G still down after " + String(mqttFails) + " tries: rebooting the modem (recovery " + String(modemRecoveries) + ")");
  String r = at("AT+CRESET", "OK", 5000);
  if (r.indexOf("OK") < 0) { Serial.println("Modem not answering: power-cycling it"); modemPowerOn(); }
  mqttFails = 0; mqttUp = false; tlsReady = false;
  modemInitAt = millis() + MODEM_BOOT_MS;
}

void apnBoot();   // apn.h
// What modemInit() does, minus the two-minute wait for the network: the normal retry loop does that waiting.
void modemReinit() {
  modemInitAt = 0;
  bool alive = false;
  for (int i = 0; i < 10 && !alive; i++) alive = at("AT", "OK", 1000).indexOf("OK") >= 0;
  if (!alive) { Serial.println("Modem silent after reboot: power-cycling it"); modemPowerOn(); modemInitAt = millis() + MODEM_BOOT_MS; return; }
  at("ATE0");
  at("AT+CPIN?", "READY", 5000);
  at("AT+CMGF=1");
  at("AT+CSCS=\"GSM\"");
  at("AT+CNMI=2,2,0,0,0");
  apnBoot();   // a SIM swapped while it was down is picked up here
  Serial.println("Modem back after reboot; reconnecting once it has the network");
}

// On the packet network? AT+CEREG? stat 1 = home, 5 = roaming. Asking the modem sends nothing over the air.
bool netRegistered() {
  String r = at("AT+CEREG?", "OK", 2000);
  int i = r.indexOf("+CEREG:"); if (i < 0) return false;
  int c = r.indexOf(',', i); if (c < 0) return false;
  int stat = r.substring(c + 1).toInt();
  return stat == 1 || stat == 5;
}

#include "apn.h"

bool mqttPublish(const String &topic, const String &payload) {
  if (!mqttUp) return false;
  if (!atData("AT+CMQTTTOPIC=0," + String(topic.length()), topic)) return false;
  if (!atData("AT+CMQTTPAYLOAD=0," + String(payload.length()), payload)) return false;
  String r = at("AT+CMQTTPUB=0,1,60", "+CMQTTPUB:", 15000);
  bool ok = r.indexOf("+CMQTTPUB: 0,0") >= 0;
  if (ok) { use4g.outMsgs++; use4g.outBytes += topic.length() + payload.length(); }
  if (!ok) { mqttUp = false; Serial.println("MQTT publish failed, link marked down"); }
  return ok;
}
#endif

int signalNum() { String r = at("AT+CSQ"); int i = r.indexOf("+CSQ: "); return i < 0 ? 99 : r.substring(i + 6).toInt(); }
int batteryMv();

String stateJson() {
  return String("\"alarm\":") + (alarmActive ? "true" : "false") +
         ",\"mains\":" + (MAINS_SENSE_FITTED ? (mainsOn ? "true" : "false") : "null") +
         ",\"batteryV\":" + (BATTERY_FITTED ? String(batteryMv() / 1000.0, 2) : String("null")) +
         ",\"signal\":" + String(signalNum()) +
         ",\"uptime_s\":" + String(millis() / 1000);
}

// One event: to smokealert/<unit>/events (the alert path) and into the shadow (the
// last-known state AWS keeps for the dashboard). Returns false if the link is down.
// Dual connection: the same event goes out on Wi-Fi AND 4G with one id, and the cloud
// keeps whichever copy lands first (cloud/ingest dedup). Wi-Fi goes first because its
// publish is queued instantly; the 4G one waits on the modem for a second or two.
bool wifiPublish(const String &json);   // wifi_link.h
uint32_t bootTag = 0, eventSeq = 0;
// Which events still go over 4G when Wi-Fi is up. Anything that matters if it's late
// or lost goes on both; routine traffic (test results, replies, status) rides Wi-Fi
// alone when it's there, because 4G data is what costs money.
bool urgentType(const String &t) { return t == "alarm" || t == "cleared" || t == "mains" || t == "battery" || t == "started"; }
bool publishEvent(const String &type, const String &text) {
#if USE_MQTT
  if (!bootTag) bootTag = esp_random();
  String id = String(bootTag, HEX) + "-" + String(++eventSeq);
  String st = stateJson();
  String body = String("{\"unit\":\"") + UNIT_ID + "\",\"id\":\"" + id + "\",\"site\":\"" + jsonEsc(SITE_NAME) + "\",\"type\":\"" + type +
              "\",\"text\":\"" + jsonEsc(text) + "\"," + st;
  if (type == "status" && (sigN || sigNone)) {
    body += ",\"sig\":{\"n\":" + String(sigN + sigNone) + ",\"min\":" + String(sigN ? sigMin : 99) + (sigN ? ",\"avg\":" + String((float)sigSum / sigN, 1) : String("")) +
            ",\"weak\":" + String(sigWeak) + ",\"none\":" + String(sigNone) + ",\"restarts\":" + String(restartsSinceReport) + ",\"drops\":" + String(dropsSinceReport) + "}";
    sigMin = 99; sigN = sigNone = sigWeak = restartsSinceReport = dropsSinceReport = 0; sigSum = 0;
  }
  bool viaWifi = wifiPublish(body + ",\"path\":\"wifi\"}");
  bool via4g = (urgentType(type) || !viaWifi) && mqttUp && mqttPublish(String("smokealert/") + UNIT_ID + "/events", body + "}");
  if (via4g)
    mqttPublish(String("$aws/things/") + UNIT_ID + "/shadow/update",
                String("{\"state\":{\"reported\":{") + st + ",\"lastEvent\":\"" + type + "\",\"lastText\":\"" + jsonEsc(text) + "\"}}}");
  if (via4g || viaWifi)
    Serial.println("DATA sent [" + type + " " + id + "]" + (via4g ? " 4G" : "") + (viaWifi ? " WiFi" : "") + ": " + text);
  return via4g || viaWifi;
#else
  return false;
#endif
}

// ---------- readings ----------
int batteryMv() { return analogReadMilliVolts(BOARD_BAT_ADC_PIN) * 2; }
int mainsMv()   { return analogReadMilliVolts(MAINS_PIN); }

String signalText() {
  String r = at("AT+CSQ");
  int i = r.indexOf("+CSQ: ");
  if (i < 0) return "unknown";
  int rssi = r.substring(i + 6).toInt();
  if (rssi == 99) return "none";
  return String(rssi) + "/31";
}

#if USE_MQTT
String wifiStatusText(); void wifiStartSetup(); void wifiForget(); void wifiBegin(); void wifiSuspend();   // wifi_link.h
bool wifiSetDetails(const String &ssid, const String &pass); String wifiDiagLine();                        // wifi_link.h
bool cmdOverWifi = false;   // which link the command being handled came in on (heavy jobs are Wi-Fi only)
String unhex(const String &h) { String o; for (unsigned i = 0; i + 1 < h.length(); i += 2) o += (char)strtol(h.substring(i, i + 2).c_str(), nullptr, 16); return o; }
#endif
String statusText() {
  uint32_t h = millis() / 3600000UL;
  return String(SITE_NAME) + " STATUS: alarm " + (alarmActive ? "ACTIVE" : "quiet") +
         ", mains " + (MAINS_SENSE_FITTED ? (mainsOn ? "on" : "OFF") : "not wired") +
         ", battery " + (BATTERY_FITTED ? String(batteryMv() / 1000.0, 2) + "V" : String("none fitted")) +
         ", signal " + signalText() +
         ", up " + String(h) + "h"
#if USE_MQTT
         + ", wifi " + wifiStatusText()
#endif
#if USE_MIC
         + ", mic " + (micOk ? "ok" : "missing")
#endif
         ;
}

// ---------- remote test ----------
void startTest(const String &from) {
  if (testState != TEST_IDLE) { reply(from, "A test is already running."); return; }
  if (alarmActive) { reply(from, "Alarm is already active, test not run."); return; }
  testBy = from;
  testStartedAt = millis();
  testSoundedAt = 0;
  testPressed = true;
  testState = TEST_RUNNING;
  pinMode(TEST_PIN, OUTPUT);
  digitalWrite(TEST_PIN, HIGH);
  Serial.println("Remote test: pressing TEST");
}

void serviceTest(uint32_t now) {
  if (testState == TEST_IDLE) return;
  (void)now;   // the test can start later in this same loop pass than `now` was read: a stale now wraps negative
  uint32_t t = millis() - testStartedAt;
  if (testPressed && t >= testPressMs) {
    testPressed = false;
    pinMode(TEST_PIN, INPUT);   // let go: float, so it never clamps whatever it is wired to
    // TODO rev G (DESIGN.md 8c): on the rev G board use digitalWrite(TEST_PIN, LOW) here instead of INPUT, so Q3's
    // gate is actively held off (the 100k pull-down is the backstop). Not changed now: prototype board in live test.
    Serial.println("Remote test: released TEST");
  }
  if (testState == TEST_RUNNING) {
    if (alarmActive && !testSoundedAt) testSoundedAt = t ? t : 1;
    // Texts block for seconds, so nothing is sent until the button is let go.
    if (testSoundedAt && !testPressed) {
      testState = TEST_SETTLING;
      // The test drives the same interconnect line the opto reads, so this proves the signal reached the
      // line, not that the siren sounded (2 Dec 2026: "PASS" after 0.3 s, which any alarm, dead or alive,
      // would get). Only a person on site can say it sounded; the cloud asks them.
      String msg = String(SITE_NAME) + ": ALARM TEST SIGNAL OK, on the alarm line after " + String(testSoundedAt / 1000.0, 1) + "s. The unit can't hear the siren: confirm it sounded.";
      Serial.println(msg);
      if (testBy == "mqtt") publishEvent("test", msg.substring(String(SITE_NAME).length() + 2));
      else sendSms(testBy, msg);
    } else if (!testSoundedAt && t >= TEST_WAIT_MS) {
      testState = TEST_IDLE;
      String msg = String(SITE_NAME) + ": ALARM TEST FAIL, the test signal never reached the alarm line within " + String(TEST_WAIT_MS / 1000) + "s. Check the test wiring.";
      Serial.println(msg);
      if (testBy == "mqtt") publishEvent("test", msg.substring(String(SITE_NAME).length() + 2));
      else {
        sendSms(testBy, msg);
        if (testBy != normalise(ADMIN_NUMBER)) sendSms(normalise(ADMIN_NUMBER), msg);
      }
    }
  } else if (testState == TEST_SETTLING) {
    if (!alarmActive && !testPressed) {
      testState = TEST_IDLE;
      Serial.println("Remote test: alarm stopped, back to normal");
    } else if (t >= TEST_QUIET_MAX_MS) {
      // Still sounding a minute after the test: don't assume it's the test.
      testState = TEST_IDLE;
      alertAll("alarm", "SMOKE ALARM still sounding 1 minute after a remote test. Check the property now.");
    }
  }
}

// ---------- incoming SMS ----------
void handleSms(const String &from, String body) {
  body.trim();
  String cmd = body;
  cmd.toUpperCase();
  bool viaData = from == "mqtt";   // commands over AWS IoT: only AWS-authorised callers can publish them
  bool known = viaData || findNumber(from) >= 0;
  bool admin = viaData || from == normalise(ADMIN_NUMBER);
  if (!known) { Serial.println("Ignored SMS from unknown " + from); return; }

  if (cmd == "STATUS") reply(from, statusText());
  else if (cmd == "PING") reply(from, "PONG");
  else if (cmd == "LIST") {
    String s = "Numbers:";
    for (int i = 0; i < numberCount; i++) s += " " + numbers[i];
    reply(from, s);
  }
  else if (cmd == "TEST") alertAll("test", "TEST alert, no action needed.");
  else if (cmd == "ALARMTEST" || cmd.startsWith("ALARMTEST ")) {
    if (!admin) reply(from, "Admin only.");
    else {
      long secs = cmd.length() > 10 ? cmd.substring(10).toInt() : 0;
      testPressMs = secs > 0 ? min((uint32_t)secs * 1000, TEST_PRESS_MAX_MS) : TEST_PRESS_MS;
      startTest(from);
    }
  }
  else if ((cmd.startsWith("ADD ") || cmd.startsWith("DEL ")) && !admin) reply(from, "Admin only.");
  else if (cmd.startsWith("ADD ")) {
    String n = normalise(body.substring(4));
    if (findNumber(n) >= 0) reply(from, n + " already saved.");
    else if (numberCount >= MAX_NUMBERS) reply(from, "List full.");
    else { numbers[numberCount++] = n; saveNumbers(); reply(from, "Added " + n); }
  }
  else if (cmd.startsWith("DEL ")) {
    String n = normalise(body.substring(4));
    int i = findNumber(n);
    if (i < 0) reply(from, n + " not found.");
    else if (n == normalise(ADMIN_NUMBER)) reply(from, "Can't remove the admin.");
    else {
      for (int j = i; j < numberCount - 1; j++) numbers[j] = numbers[j + 1];
      numberCount--; saveNumbers(); reply(from, "Removed " + n);
    }
  }
#if USE_MQTT
  // New Wi-Fi details from the owner's app, sent over 4G when their Wi-Fi changed: WIFISET <ssid hex> <password hex>.
  // Hex, because names and passwords carry spaces and case that the command line would mangle.
  else if (cmd.startsWith("WIFISET ") && admin) {
    int sp = body.indexOf(' ', 8);
    String ssid = unhex(body.substring(8, sp < 0 ? body.length() : sp)), pass = sp < 0 ? String("") : unhex(body.substring(sp + 1));
    if (!ssid.length() || ssid.length() > 32 || pass.length() > 63) reply(from, "Wi-Fi details not saved: the name or password is the wrong length.");
    else { wifiSetDetails(ssid, pass); reply(from, "New Wi-Fi details saved for " + ssid + ". Joining now."); }
  }
  // Heavy: the full diagnostic dump (~1 KB). Wi-Fi only, unless sent over 4G on purpose ("DIAG 4G").
  else if ((cmd == "DIAG" || cmd == "DIAG 4G") && admin) {
    if (!cmdOverWifi && cmd != "DIAG 4G") reply(from, "DIAG is a heavy job and only runs over Wi-Fi. Send DIAG 4G to run it over 4G on purpose.");
    else {
      String r = "DIAG. Up " + String(millis() / 1000) + "s, reset reason " + String((int)esp_reset_reason()) + ", free heap " + String(ESP.getFreeHeap()) + ". ";
      String m = at("AT+CGMR"); m.replace("\r", " "); m.replace("\n", " "); m.replace("OK", ""); m.trim(); r += "Modem " + m + ". ";
      String q = at("AT+CICCID"); int qi = q.indexOf("+ICCID:"); if (qi >= 0) r += "ICCID " + q.substring(qi + 8, q.indexOf('\r', qi)) + ". ";
      String o = at("AT+COPS?"); int oi = o.indexOf('"'); if (oi >= 0) r += "Operator " + o.substring(oi + 1, o.indexOf('"', oi + 1)) + ". ";
      r += "SIM APN " + apnDescribe() + ". ";
      r += "Signal " + String(signalNum()) + "/31, on network " + String(netRegistered() ? "yes" : "no") + ". 4G fails " + String(mqttFails) + ", costly " + String(costlyFails) + ", modem restarts " + String(modemRecoveries) + ". ";
      r += "Wi-Fi: " + wifiDiagLine() + ". Usage since last USAGE: 4G out " + String(use4g.outBytes) + "B in " + String(use4g.inBytes) + "B, Wi-Fi out " + String(useWifi.outBytes) + "B.";
      reply(from, r);
    }
  }
  else if (cmd == "WIFISETUP" && admin) {
    wifiStartSetup();
    reply(from, "Wi-Fi setup hotspot on for 10 min: join SmokeAlert-Setup (password " WIFI_SETUP_PASS "), pick your network, enter its password.");   // OSC-010: value from secrets.h, never written here
  }
  // Remote recovery, for when the 4G is stuck but the unit still answers over Wi-Fi.
  // The carrier's gateway name. Normally found automatically; set by hand only for a SIM the board doesn't know.
  else if ((cmd == "APN" || cmd.startsWith("APN ")) && admin) {
    String arg = body.length() > 4 ? body.substring(4) : String("");
    String a = arg; a.trim(); String up = a; up.toUpperCase();
    reply(from, apnCommand(arg));
    if (a.length() && up != "AUTO" && a.length() <= 62 && a.indexOf('"') < 0) { delay(500); apnApply(a); }
  }
  else if (cmd == "MODEMRESET" && admin) { reply(from, "Rebooting the 4G modem. Back on 4G in about a minute if the SIM and signal are good."); modemRecover(); }
  else if (cmd == "REBOOT" && admin) { reply(from, "Restarting the whole unit. Back in about a minute."); delay(1500); ESP.restart(); }
  else if (cmd == "WIFIFORGET" && admin) { wifiForget(); reply(from, "Wi-Fi details forgotten, 4G only."); }
#endif
  else if (cmd.startsWith("TESTMODE") && admin) {
    long mins = cmd.length() > 9 ? constrain(cmd.substring(9).toInt(), 0, 60) : 20;
    testModeUntil = mins ? millis() + mins * 60000UL : 0;
    reply(from, mins ? "Inspection mode for " + String(mins) + " min: alarms sounding are logged as the test, no alert." : String("Inspection mode off."));
  }
  else if (cmd == "USAGE" && admin) {
    // Snapshot and reset first, so the reply itself counts towards the next window.
    LinkUse g = use4g, w = useWifi; uint32_t secs = (millis() - usageSince) / 1000;
    use4g = {}; useWifi = {}; usageSince = millis();
    // Wire estimate per message: TLS record 29 + TCP/IP 40 + MQTT header ~4, the PUBACK
    // back (same again) and ~2 bare TCP ACKs: about 230 bytes on top of topic + payload.
    uint32_t wire4g = g.outBytes + g.inBytes + (g.outMsgs + g.inMsgs) * 230;
    reply(from, "USAGE over " + String(secs) + "s. 4G: out " + String(g.outMsgs) + " msgs/" + String(g.outBytes) + "B, in " +
                String(g.inMsgs) + "/" + String(g.inBytes) + "B, ~" + String(wire4g) + "B on the wire. Wi-Fi: out " +
                String(w.outMsgs) + "/" + String(w.outBytes) + "B, in " + String(w.inMsgs) + "/" + String(w.inBytes) + "B. Keepalives not included.");
  }
#if USE_MQTT
  else if (cmd.startsWith("WIFIOFF") && admin) {
    long mins = cmd.length() > 8 ? constrain(cmd.substring(8).toInt(), 1, 60) : 10;
    reply(from, "Wi-Fi off for " + String(mins) + " min, back by itself.");
    delay(500);
    wifiSuspend(); wifiOffUntil = millis() + mins * 60000UL;
  }
#endif
  else if (cmd.startsWith("OFFLINE ") && admin) {
    // Bench drill for offline alerts: radio off, so AWS sees the unit vanish exactly as
    // it would on a power or signal loss, then back on to prove it reconnects by itself.
    long mins = constrain(cmd.substring(8).toInt(), 1, 30);
    reply(from, "Going offline for " + String(mins) + " min (radio off), back by itself.");
    delay(2000);
    at("AT+CFUN=4", "OK", 10000);
    mqttUp = false;
    offlineUntil = millis() + mins * 60000UL;
  }
  // Anything else gets no reply: answering free text from another automated number
  // (a bot, a gateway) is how two machines end up texting each other all night.
  else Serial.println("No reply to unrecognised SMS from " + from + ": " + body);
}

// +CMT: "+614xxxxxxxx","","26/11/05,10:00:00+44"   then the message on the next line
String pendingFrom;
int mqttRxNext = 0;        // 1 = next line is a topic, 2 = next line is a payload
String mqttRxPayload;
void pollModem() {
  while (modem.available()) {
    char c = modem.read();
    if (c == '\n') {
      lineBuf.trim();
#if USE_MQTT
      if (lineBuf.startsWith("+CMQTTCONNLOST") || lineBuf.startsWith("+CMQTTNONET")) {
        mqttUp = false; Serial.println("MQTT link lost: " + lineBuf);
      } else if (lineBuf.startsWith("+CMQTTRXPAYLOAD:")) {
        mqttRxNext = 2;
      } else if (lineBuf.startsWith("+CMQTTRXTOPIC:")) {
        mqttRxNext = 1;
      } else if (mqttRxNext == 1) {
        mqttRxNext = 0;   // topic line: only our cmd topic is subscribed
      } else if (mqttRxNext == 2) {
        mqttRxNext = 0; mqttRxPayload = lineBuf;
      } else if (lineBuf.startsWith("+CMQTTRXEND:")) {
        String cmd = mqttRxPayload; mqttRxPayload = "";
        use4g.inMsgs++; use4g.inBytes += cmd.length() + 30;   // + the topic it arrived on
        Serial.println("DATA command: " + cmd);
        cmdOverWifi = false; handleSms("mqtt", cmd);
      } else
#endif
      if (lineBuf.startsWith("+CMT:")) {
        int a = lineBuf.indexOf('"'), b = lineBuf.indexOf('"', a + 1);
        pendingFrom = (a >= 0 && b > a) ? lineBuf.substring(a + 1, b) : "";
      } else if (pendingFrom.length() && lineBuf.length()) {
        String from = normalise(pendingFrom);
        pendingFrom = "";
        Serial.println("SMS from " + from + ": " + lineBuf);
        handleSms(from, lineBuf);
      }
      lineBuf = "";
    } else if (c != '\r') {
      lineBuf += c;
    }
  }
}

#if USE_MQTT
#include "wifi_link.h"
#endif

// ---------- main ----------
void setup() {
  Serial.begin(115200);
  delay(500);
  // Idle = floating (high impedance), not LOW. Wired through a 4N25 that is simply "off";
  // wired straight onto an interconnect I line (bench only, alarm on battery) a LOW pin
  // would short the interconnect and blind the alarm input.
  pinMode(TEST_PIN, INPUT);
  // TODO rev G (DESIGN.md 8c): on the rev G board set TEST_PIN OUTPUT LOW here (test off at boot); the floating
  // idle above is only right for the prototype's 4N25 / bench wiring. Not changed now: prototype in live test.
  Serial.println("\nMr Sparky Smoke Alert 4G starting");

  pinMode(ALARM_PIN, INPUT_PULLUP);
  pinMode(MAINS_PIN, INPUT);
  analogSetPinAttenuation(MAINS_PIN, ADC_11db);
  analogSetPinAttenuation(BOARD_BAT_ADC_PIN, ADC_11db);

  prefs.begin("smokealert", false);
  loadNumbers();
#if USE_MQTT
  wifiBegin();
#endif

  modem.begin(115200, SERIAL_8N1, MODEM_RX_PIN, MODEM_TX_PIN);
  modemPowerOn();
  if (!modemInit()) Serial.println("MODEM NOT RESPONDING - check SIM, antenna and battery");

#if USE_MIC
  micInit();
#endif
  alarmRaw = alarmActive = digitalRead(ALARM_PIN) == LOW;
  mainsRaw = mainsOn = MAINS_SENSE_FITTED && mainsMv() > MAINS_ON_MV;   // unwired IO39 floats: ignore it
#if USE_MQTT
  apnBoot();
  mqttConnect();
#endif
  alertAll("started", "Unit started. " + statusText());
  lastHeartbeat = millis();
}

void loop() {
  pollModem();
  uint32_t now = millis();
#if USE_MQTT
  wifiService(now);
  if (pendingN) {
    String c = pendingCmds[0];
    for (int i = 1; i < pendingN; i++) pendingCmds[i - 1] = pendingCmds[i];
    pendingN--;
    use4g.inMsgs++; use4g.inBytes += c.length() + 30;
    Serial.println("DATA command: " + c);
    handleSms("mqtt", c);
  }
#endif

  // smoke alarm: relay input and/or microphone
  bool relay = digitalRead(ALARM_PIN) == LOW;
  bool heard = false;
#if USE_MIC
  micPoll();
  heard = micAlarm();
#endif
  bool a = relay || heard;
  if (a != alarmRaw) { alarmRaw = a; alarmChangedAt = now; }
  if (alarmRaw != alarmActive && now - alarmChangedAt > ALARM_DEBOUNCE) {
    alarmActive = alarmRaw;
    String how = !alarmActive ? "" : relay && heard ? " (relay + sound)" : relay ? " (relay)" : " (sound)";
    if (testModeUntil && testState == TEST_IDLE)
      // During an inspection the person on site presses TEST on purpose: confirm what the
      // unit heard (it goes beside the recording in the test record), raise no alarm.
      publishEvent("heard", alarmActive ? "Alarm sounding" + how + " during the inspection." : String("Alarm stopped."));
    else if (testState == TEST_IDLE)
      alertAll(alarmActive ? "alarm" : "cleared",
               alarmActive ? "SMOKE ALARM ACTIVATED" + how + ". Check the property now."
                           : String("Smoke alarm has cleared."));
    else
      Serial.println(String("Alarm ") + (alarmActive ? "on" : "off") + how + " during remote test, alert held");
#if USE_MQTT
    // The alarm is the one moment the link must work. Wi-Fi and a text were tried above (a text often still goes
    // when the data link is stuck); a stuck 4G is then rebooted now, not after three more minutes of retries.
    if (alarmActive && !mqttUp && !modemInitAt && !offlineUntil) modemRecover();
#endif
  }
  serviceTest(now);
  if (testModeUntil && (int32_t)(now - testModeUntil) >= 0) { testModeUntil = 0; Serial.println("Inspection mode over"); }

  // mains
  bool m = MAINS_SENSE_FITTED && mainsMv() > MAINS_ON_MV;
  if (m != mainsRaw) { mainsRaw = m; mainsChangedAt = now; }
  if (MAINS_SENSE_FITTED && mainsRaw != mainsOn && now - mainsChangedAt > MAINS_DEBOUNCE) {
    mainsOn = mainsRaw;
    alertAll("mains", mainsOn ? "Mains power restored." : "Mains power lost, running on battery.");
#if USE_MQTT
    if (mainsOn) wifiBegin(); else wifiSuspend();   // Wi-Fi is the hungry radio: off while on battery
#endif
  }

  // battery (only meaningful while on battery)
  int bmv = batteryMv();
  if (BATTERY_FITTED && !battLowSent && !mainsOn && bmv < BATT_LOW_MV) {
    battLowSent = true;
    alertAll("battery", "Backup battery low (" + String(bmv / 1000.0, 2) + "V).");
  }
  bool battWasOut = (battLowSent || battGoneSent) && bmv > BATT_OK_MV;
  if (battLowSent && bmv > BATT_OK_MV) battLowSent = false;
  // A missing backup is a fault whatever the mains is doing: on mains it would otherwise only show at the next power cut.
  if (BATTERY_FITTED && !battGoneSent && mainsOn && bmv < BATT_GONE_MV) {
    battGoneSent = true;
    alertAll("battery", "Backup battery disconnected (" + String(bmv / 1000.0, 2) + "V). The unit has no backup in a power cut.");
  }
  if (battGoneSent && bmv > BATT_OK_MV) battGoneSent = false;
  if (battWasOut) publishEvent("battery_ok", "Backup battery OK again (" + String(bmv / 1000.0, 2) + "V).");   // history only: data, never a text

#if USE_MQTT
  if (wifiOffUntil && (int32_t)(now - wifiOffUntil) >= 0) { wifiOffUntil = 0; wifiBegin(); }
  if (offlineUntil && (int32_t)(now - offlineUntil) >= 0) {
    offlineUntil = 0;
    at("AT+CFUN=1", "OK", 10000);
    Serial.println("Radio back on after OFFLINE drill");
    mqttLastTry = now - MQTT_RETRY_MS + 20000;   // give it ~20 s to re-register, then reconnect
  }
  // 4G just dropped: say so over Wi-Fi straight away. AWS only notices when its keep-alive runs
  // out, five minutes and more later. Not during the OFFLINE drill, which has already said so.
  static bool was4gUp = false;
  if (!offlineUntil && !modemInitAt && testState == TEST_IDLE && now - lastSigPoll > SIGNAL_POLL_MS) {
    lastSigPoll = now;
    int q = signalNum();
    if (q == 99) sigNone++; else { sigN++; sigSum += q; if (q < sigMin) sigMin = q; if (q < SIGNAL_WEAK_CSQ) sigWeak++; }
    noSigStreak = q == 99 ? noSigStreak + 1 : 0;
    if (mqttUp && noSigStreak >= 2) { mqttUp = false; lostWhy = " (no signal for a minute)"; Serial.println("No 4G signal for a minute: link marked down"); }
    if (!mqttUp && lastCsq == 99 && q != 99) { Serial.println("4G signal back (" + String(q) + "/31): reconnecting now"); mqttLastTry = 0; }
    lastCsq = q;
  }
  if (was4gUp && !mqttUp && !offlineUntil) { dropsSinceReport++; publishEvent("link4g", "4G data link lost" + lostWhy + ". Reconnecting, and rebooting the modem if it stays down."); }
  lostWhy = "";
  was4gUp = mqttUp;
  if (modemInitAt && (int32_t)(now - modemInitAt) >= 0) { modemReinit(); mqttLastTry = now - MQTT_RETRY_MS + 15000; }
  apnService(now);   // signal but no data: find the APN (asks the modem only, no data used)
  // An undelivered alarm overrides the usual hold on reconnecting while the alarm sounds, and retries every 20 s.
  // Data: an attempt off the network costs nothing, so it stays every minute. One on the network costs a TLS
  // handshake (~6 KB) whether or not it works, so those back off 1, 2, 4, 8, then every 15 min: a SIM out of
  // credit or blocked by the carrier costs ~25 KB an hour, not ~350 KB.
  uint32_t retryMs = alarmUndelivered ? 20000 : costlyFails ? min(MQTT_RETRY_MS << min(costlyFails - 1, 4), 900000UL) : MQTT_RETRY_MS;
  if (!offlineUntil && !modemInitAt && !apnHunting && !mqttUp && now - mqttLastTry > retryMs && testState == TEST_IDLE && (!alarmActive || alarmUndelivered)) {
    bool onNet = netRegistered();
    if (!onNet) { mqttFails++; mqttLastTry = now; Serial.println("4G not on the network: connect skipped, nothing sent (" + String(mqttFails) + " in a row)"); }
    if (onNet && mqttConnect()) {
      costlyFails = 0;
      publishEvent("status", "Data link back up. " + statusText());
      if (alarmUndelivered) {
        alarmUndelivered = false;
        String ago = String((now - alarmUndeliveredAt) / 60000) + " min";
        alertAll("alarm", alarmActive ? "SMOKE ALARM ACTIVATED " + ago + " ago and still sounding (sent late: the unit was offline). Check the property now."
                                      : "SMOKE ALARM sounded " + ago + " ago while the unit was offline, and has stopped since. Check the property.");
      }
    }
    else {
      if (onNet) costlyFails++;
      if (mqttFails >= (MQTT_FAILS_BEFORE_RESET << min(modemRecoveries, 4))) modemRecover();   // 3, 6, 12, 24, then every 48 tries
    }
  }
  if ((mqttUp || wifiMqttUp) && now - lastStatusAt > (wifiMqttUp ? STATUS_WIFI_MS : STATUS_EVERY_MS)) { lastStatusAt = now; publishEvent("status", statusText()); }
#endif

  // weekly heartbeat
  if (now - lastHeartbeat > HEARTBEAT_MS) {
    lastHeartbeat = now;
    if (!publishEvent("status", "Weekly check-in. " + statusText())) sendSms(normalise(ADMIN_NUMBER), "Weekly check-in. " + statusText());
  }

  delay(20);
}
