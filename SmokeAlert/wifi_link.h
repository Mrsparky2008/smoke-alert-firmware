// Wi-Fi: the second link, up at the same time as 4G (DESIGN.md section 4, dual connection).
//
// 4G stays the main path. When Wi-Fi details are saved, the ESP32 joins the network and
// opens its own TLS MQTT connection to AWS IoT as "<unit>-wifi" (a second thing on the
// same certificate: one shared client ID would make AWS drop one of them).
//
// Wi-Fi details never pass through anyone else: WIFISETUP turns on a "SmokeAlert-Setup"
// hotspot for 10 minutes, and the person on site picks the network and types the password
// on a page served by the unit itself. Saved in flash (Preferences), used from then on.
//
// Included from SmokeAlert.ino after prefs, UNIT_ID, the certificates and handleSms().
#pragma once
#include <WiFi.h>
#include <WebServer.h>
#include <DNSServer.h>
#include "mqtt_client.h"

#define WIFI_ID UNIT_ID "-wifi"
static const char *SETUP_SSID = "SmokeAlert-Setup";
#ifndef WIFI_SETUP_PASS
#error "secrets.h has no WIFI_SETUP_PASS: regenerate it with newunit.ps1 (it comes from Secrets Manager, smoke-alert/firmware/wifi-setup-pass)"
#endif
static const char *SETUP_PASS = WIFI_SETUP_PASS;      // from secrets.h (OSC-010). Bench only; product setup goes through the portal
static const uint32_t SETUP_MS = 10UL * 60 * 1000;

static esp_mqtt_client_handle_t wifiMqtt = nullptr;
static volatile bool wifiMqttUp = false;
static volatile bool wifiUpReported = false;
static char wifiCmdBuf[256];                           // command received over Wi-Fi, run from loop()
static volatile bool wifiCmdReady = false;
static WebServer *setupWeb = nullptr;
static DNSServer *setupDns = nullptr;
static uint32_t setupUntil = 0;
static String wifiSsid;
// Diagnosis: why the Wi-Fi is down, reported once per outage after WIFI_DIAG_AFTER_MS so the owner can be told
// what to do (renamed network, changed password, internet down). Over 4G, since the Wi-Fi is down: one small event.
static const uint32_t WIFI_DIAG_AFTER_MS = 5UL * 60 * 1000;
static volatile int wifiDiscReason = 0;
static uint32_t wifiDownSince = 0;
static bool wifiDiagSent = false, wifiOffOnPurpose = false, wifiEventsHooked = false;

// Runs in the MQTT client's own task: copy only, never touch the modem or Strings here.
static void wifiMqttEvent(void *, esp_event_base_t, int32_t id, void *data) {
  esp_mqtt_event_handle_t e = (esp_mqtt_event_handle_t)data;
  if (id == MQTT_EVENT_CONNECTED) {
    wifiMqttUp = true;
    esp_mqtt_client_subscribe(wifiMqtt, "smokealert/" WIFI_ID "/cmd", 1);
  } else if (id == MQTT_EVENT_DISCONNECTED) {
    wifiMqttUp = false; wifiUpReported = false;
  } else if (id == MQTT_EVENT_DATA && !wifiCmdReady) {
    int n = e->data_len < (int)sizeof(wifiCmdBuf) - 1 ? e->data_len : (int)sizeof(wifiCmdBuf) - 1;
    memcpy(wifiCmdBuf, e->data, n); wifiCmdBuf[n] = 0;
    wifiCmdReady = true;
  }
}

static void wifiMqttStart() {
  esp_mqtt_client_config_t cfg = {};
  cfg.broker.address.uri = "mqtts://" IOT_ENDPOINT ":8883";
  cfg.broker.verification.certificate = IOT_CA;
  cfg.credentials.client_id = WIFI_ID;
  cfg.credentials.authentication.certificate = IOT_CERT;
  cfg.credentials.authentication.key = IOT_KEY;
  cfg.session.keepalive = WIFI_KEEPALIVE_S;   // Wi-Fi is free: a dead unit shows offline in ~90 s
  wifiMqtt = esp_mqtt_client_init(&cfg);
  esp_mqtt_client_register_event(wifiMqtt, MQTT_EVENT_ANY, wifiMqttEvent, nullptr);
  esp_mqtt_client_start(wifiMqtt);
  Serial.println("Wi-Fi: starting AWS connection as " WIFI_ID);
}

bool wifiPublish(const String &json) {
  if (!wifiMqtt || !wifiMqttUp) return false;
  bool ok = esp_mqtt_client_publish(wifiMqtt, "smokealert/" WIFI_ID "/events", json.c_str(), json.length(), 1, 0) >= 0;
  if (ok) { useWifi.outMsgs++; useWifi.outBytes += strlen("smokealert/" WIFI_ID "/events") + json.length(); }
  return ok;
}

String wifiStatusText() {
  if (!wifiSsid.length()) return "not set";
  if (WiFi.getMode() == WIFI_OFF) return wifiSsid + " (off)";
  if (WiFi.status() != WL_CONNECTED) return wifiSsid + " (not connected)";
  return wifiSsid + " " + String(WiFi.RSSI()) + "dBm, " + (wifiMqttUp ? "linked" : "joining");
}

static String htmlEsc(const String &s) {
  String o; for (size_t i = 0; i < s.length(); i++) { char c = s[i];
    if (c == '<') o += "&lt;"; else if (c == '>') o += "&gt;"; else if (c == '&') o += "&amp;"; else if (c == '"') o += "&quot;"; else o += c; }
  return o;
}

// The setup page. The phone has no internet while it is on the hotspot, so everything is inline:
// system fonts, no images, no web fonts.
static const char SETUP_CSS[] PROGMEM =
  ":root{--ink:#14213d;--muted:#5d6b85;--line:#dde3ee;--bg:#f2f5fa;--card:#fff;--brand:#0f2f6e;--spark:#ffd21f;--ok:#17845a;--ok-soft:#e1f3ea}"
  "@media (prefers-color-scheme:dark){:root{--ink:#e8edf6;--muted:#9aa6bd;--line:#2a3550;--bg:#0b1222;--card:#141d33;--ok:#3cc488;--ok-soft:#10291f}}"
  "*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.45 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;-webkit-text-size-adjust:100%}"
  ".top{background:var(--brand);color:#fff;padding:22px 20px 26px}.mark{display:flex;align-items:center;gap:10px}"
  ".logo{width:36px;height:36px;border-radius:10px;background:var(--spark);color:var(--brand);display:grid;place-items:center;font-weight:800;font-size:18px}"
  ".mark b{font-size:18px;letter-spacing:.02em}.mark small{display:block;font-size:12px;opacity:.75}"
  ".top h1{font-size:26px;line-height:1.15;margin:18px 0 6px}.top p{margin:0;opacity:.85;font-size:15px}"
  "main{max-width:460px;margin:0 auto;padding:4px 16px 32px}"
  ".card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:6px;margin:0 0 14px;box-shadow:0 6px 20px rgba(15,47,110,.08)}"
  ".h{font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:18px 6px 8px}"
  ".net{display:flex;align-items:center;gap:12px;padding:13px 12px;border-radius:12px;cursor:pointer}.net+.net{border-top:1px solid var(--line)}"
  ".net input{width:20px;height:20px;accent-color:var(--brand);margin:0}.net .nm{flex:1;font-weight:600;overflow-wrap:anywhere}.net .lock,.net .bars{flex:none}"
  ".net:has(input:checked){background:var(--bg)}"
  ".bars{display:flex;gap:2px;align-items:flex-end;height:16px}.bars i{width:4px;border-radius:1px;background:var(--line)}"
  ".bars i:nth-child(1){height:5px}.bars i:nth-child(2){height:8px}.bars i:nth-child(3){height:12px}.bars i:nth-child(4){height:16px}.bars i.on{background:var(--brand)}"
  "@media (prefers-color-scheme:dark){.bars i.on{background:var(--spark)}}"
  ".lock{font-size:13px;color:var(--muted)}"
  "label.f{display:block;font-size:14px;font-weight:600;margin:0 6px 6px}"
  "input.t{width:100%;padding:14px;border:1px solid var(--line);border-radius:12px;background:var(--card);color:var(--ink);font:inherit;font-size:16px}"
  ".pw{position:relative}.pw button{position:absolute;right:8px;top:8px;border:0;background:var(--bg);color:var(--ink);border-radius:8px;padding:6px 10px;font-family:inherit;font-weight:600;font-size:13px}"
  ".go{display:block;width:100%;margin-top:18px;padding:16px;border:0;border-radius:14px;background:var(--spark);color:var(--brand);font-family:inherit;font-weight:700;font-size:17px}"
  ".note{color:var(--muted);font-size:13px;margin:14px 6px 0}"
  ".done{text-align:center;padding:28px 18px}.tick{width:64px;height:64px;border-radius:50%;background:var(--ok-soft);color:var(--ok);display:grid;place-items:center;font-size:34px;margin:0 auto 14px}"
  ".done h2{margin:0 0 6px;font-size:22px}.done p{margin:0 0 10px;color:var(--muted)}";

static String setupHead(const String &title, const String &sub) {
  return String("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
    "<title>OSCAR Wi-Fi setup</title><style>") + FPSTR(SETUP_CSS) + "</style><body>"
    "<div class=top><div class=mark><span class=logo>O</span><span><b>OSCAR</b><small>" UNIT_ID " &middot; early warning alert module</small></span></div>"
    "<h1>" + title + "</h1><p>" + sub + "</p></div><main>";
}

static String bars(int rssi) {
  int n = rssi >= -55 ? 4 : rssi >= -67 ? 3 : rssi >= -78 ? 2 : 1;
  String b = "<span class=bars aria-label='signal " + String(n) + " of 4'>";
  for (int i = 1; i <= 4; i++) b += i <= n ? "<i class=on></i>" : "<i></i>";
  return b + "</span>";
}

static void setupPage() {
  int n = WiFi.scanNetworks();
  String list, seen = "\n";
  for (int i = 0; i < n; i++) {
    String s = WiFi.SSID(i);
    if (!s.length() || seen.indexOf("\n" + s + "\n") >= 0) continue;
    seen += s + "\n";
    bool open = WiFi.encryptionType(i) == WIFI_AUTH_OPEN;
    list += "<label class=net><input type=radio name=s value=\"" + htmlEsc(s) + "\"" + (list.length() ? "" : " checked") + "><span class=nm>" + htmlEsc(s) + "</span>"
         + (open ? "<span class=lock>open</span>" : "<span class=lock>&#128274;</span>") + bars(WiFi.RSSI(i)) + "</label>";
  }
  if (!list.length()) list = "<p class=note>No networks found nearby. Type the name below.</p>";
  setupWeb->send(200, "text/html", setupHead("Connect to Wi-Fi",
      "4G stays the main link. Wi-Fi is a second path, so alerts still get through if one drops.")
    + "<form method=post action=/save><div class=h>Networks nearby</div><div class=card>" + list + "</div>"
    "<div class=h>Not listed?</div><input class=t name=s2 placeholder='Type the network name' autocapitalize=off autocorrect=off>"
    "<div class=h>Password</div><div class=pw><input class=t id=p name=p type=password autocomplete=off placeholder='Wi-Fi password'>"
    "<button type=button onclick=\"var p=document.getElementById('p');p.type=p.type=='password'?'text':'password';this.textContent=p.type=='password'?'Show':'Hide'\">Show</button></div>"
    "<button class=go>Save and connect</button>"
    "<p class=note>The password stays on this unit. It is never sent to Mr Sparky.</p></form></main></body></html>");
}

static void setupSave() {
  String s = setupWeb->arg("s2"); s.trim(); if (!s.length()) s = setupWeb->arg("s");
  String p = setupWeb->arg("p");
  prefs.putString("wifiSsid", s); prefs.putString("wifiPass", p);
  wifiSsid = s;
  setupWeb->send(200, "text/html", setupHead("Saved", "Joining " + htmlEsc(s) + " now.")
    + "<div class='card done'><div class=tick>&#10003;</div><h2>Connecting to " + htmlEsc(s) + "</h2>"
    "<p>This takes a few seconds. The setup hotspot turns itself off in a minute.</p>"
    "<p>You can close this page and rejoin your usual Wi-Fi.</p></div></main></body></html>");
  WiFi.begin(s.c_str(), p.c_str());
  setupUntil = millis() + 60000;   // keep the page up a moment so the phone sees the answer
  Serial.println("Wi-Fi: details saved for " + s);
}

void wifiStartSetup() {
  WiFi.mode(WIFI_AP_STA);
  WiFi.softAP(SETUP_SSID, SETUP_PASS);
  if (!setupDns) setupDns = new DNSServer();
  setupDns->start(53, "*", WiFi.softAPIP());          // any address -> this page (captive portal)
  if (!setupWeb) {
    setupWeb = new WebServer(80);
    setupWeb->on("/", setupPage);
    setupWeb->on("/save", HTTP_POST, setupSave);
    setupWeb->onNotFound([]() { setupWeb->sendHeader("Location", "http://" + WiFi.softAPIP().toString() + "/"); setupWeb->send(302); });
  }
  setupWeb->begin();
  setupUntil = millis() + SETUP_MS;
  Serial.println("Wi-Fi: setup hotspot on: " + String(SETUP_SSID));
}

static void wifiStopSetup() {
  if (setupWeb) setupWeb->stop();
  if (setupDns) setupDns->stop();
  WiFi.softAPdisconnect(true);
  WiFi.mode(wifiSsid.length() ? WIFI_STA : WIFI_OFF);
  setupUntil = 0;
  Serial.println("Wi-Fi: setup hotspot off");
}

// Off but remembered: on battery (mains sense), and as the first half of forgetting.
void wifiSuspend() {
  if (wifiMqtt && wifiMqttUp) { esp_mqtt_client_disconnect(wifiMqtt); delay(300); }   // a clean goodbye: AWS marks it offline at once
  if (wifiMqtt) { esp_mqtt_client_stop(wifiMqtt); esp_mqtt_client_destroy(wifiMqtt); wifiMqtt = nullptr; }
  wifiMqttUp = false; wifiUpReported = false; WiFi.disconnect(true); WiFi.mode(WIFI_OFF);
  wifiOffOnPurpose = true; wifiDownSince = 0;
  Serial.println("Wi-Fi: off");
}

void wifiForget() {
  prefs.remove("wifiSsid"); prefs.remove("wifiPass"); wifiSsid = "";
  wifiSuspend();
}

void wifiBegin() {
  wifiOffOnPurpose = false; wifiDownSince = 0; wifiDiagSent = false;
  if (!wifiEventsHooked) {
    wifiEventsHooked = true;
    WiFi.onEvent([](WiFiEvent_t e, WiFiEventInfo_t info) { if (e == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) wifiDiscReason = info.wifi_sta_disconnected.reason; });
  }
  wifiSsid = prefs.getString("wifiSsid", "");
  if (!wifiSsid.length()) { WiFi.mode(WIFI_OFF); return; }
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(wifiSsid.c_str(), prefs.getString("wifiPass", "").c_str());
  Serial.println("Wi-Fi: joining " + wifiSsid);
}

// Called every loop: hotspot, starting the AWS link once there's an IP, commands, "up" event.
void wifiService(uint32_t now) {
  if (setupUntil) {
    setupDns->processNextRequest(); setupWeb->handleClient();
    if ((int32_t)(now - setupUntil) >= 0) wifiStopSetup();
  }
  if (!wifiMqtt && WiFi.status() == WL_CONNECTED) wifiMqttStart();
  if (wifiMqttUp && !wifiUpReported) {
    wifiUpReported = true;
    String t = "Wi-Fi link up (" + wifiSsid + ", " + String(WiFi.RSSI()) + " dBm).";
    wifiPublish(String("{\"unit\":\"") + UNIT_ID + "\",\"path\":\"wifi\",\"type\":\"online\",\"text\":\"" + jsonEsc(t) + "\"}");
    Serial.println(t);
  }
  if (wifiCmdReady) {
    String cmd = wifiCmdBuf; wifiCmdReady = false;
    useWifi.inMsgs++; useWifi.inBytes += cmd.length() + strlen("smokealert/" WIFI_ID "/cmd");
    Serial.println("Wi-Fi command: " + cmd);
    cmdOverWifi = true; handleSms("mqtt", cmd); cmdOverWifi = false;
  }
  // Down long enough to matter: work out why, say so once.
  if (wifiSsid.length() && !wifiOffOnPurpose && !setupUntil && !wifiMqttUp) {
    if (!wifiDownSince) wifiDownSince = now ? now : 1;
    if (!wifiDiagSent && now - wifiDownSince > WIFI_DIAG_AFTER_MS) { wifiDiagSent = true; publishEvent("wifi_diag", wifiDiagLine()); }
  } else if (wifiMqttUp) { wifiDownSince = 0; wifiDiagSent = false; }
}

// [code] then words. Codes: not_found (renamed, or the router is off), auth (password changed),
// no_internet (joined the network, can't reach AWS), unknown.
String wifiDiagLine() {
  if (!wifiSsid.length()) return "[none] No Wi-Fi details saved";
  if (wifiMqttUp) return "[ok] Connected to " + wifiSsid + ", " + String(WiFi.RSSI()) + " dBm";
  int r = wifiDiscReason;
  if (WiFi.status() == WL_CONNECTED) return "[no_internet] Joined " + wifiSsid + " but can't reach the internet";
  if (r == 201) return "[not_found] Can't find the network " + wifiSsid + " (renamed, or the router is off)";
  if (r == 202 || r == 15 || r == 204 || r == 2) return "[auth] The password for " + wifiSsid + " was refused (changed?)";
  return "[unknown] Not connected to " + wifiSsid + " (reason " + String(r) + ")";
}

// New details sent from the owner's app over 4G (WIFISET). Saved like the setup page saves them.
bool wifiSetDetails(const String &ssid, const String &pass) {
  prefs.putString("wifiSsid", ssid); prefs.putString("wifiPass", pass);
  if (wifiMqtt) { esp_mqtt_client_stop(wifiMqtt); esp_mqtt_client_destroy(wifiMqtt); wifiMqtt = nullptr; }
  wifiMqttUp = false; wifiUpReported = false; WiFi.disconnect(true);
  wifiBegin();
  Serial.println("Wi-Fi: new details saved over 4G for " + ssid);
  return true;
}
