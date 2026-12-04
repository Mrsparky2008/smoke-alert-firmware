/*
  Smoke alarm sound detection with an INMP441 I2S microphone.

  Australian smoke alarms sound the temporal-3 pattern: three ~0.5 s beeps
  0.5 s apart, then ~1.5 s quiet, repeating. The horn is a piezo at roughly
  3-3.6 kHz. This listens for that tone with a Goertzel filter, then checks the
  timing, and only calls it an alarm after two full cycles - so a TV, a phone
  or a single beep doesn't trigger it.

  Wiring (INMP441 -> LILYGO):
    VDD -> 3V3   GND -> GND   L/R -> GND (left channel)
    SCK -> GPIO18   WS -> GPIO19   SD -> GPIO23
*/
#pragma once
#include <Arduino.h>
#include <ESP_I2S.h>

#define MIC_BCLK_PIN  18
#define MIC_WS_PIN    19
#define MIC_SD_PIN    23

const int   MIC_RATE        = 16000;
const int   MIC_BLOCK       = 256;      // 16 ms per block
const float MIC_TONES[]     = {3000, 3200, 3400, 3600};  // Hz, horn band
const float MIC_TONE_RATIO  = 0.30;     // share of block energy in the horn band
const float MIC_MIN_RMS     = 300;      // ignore near-silence (raw units; tune on the bench)
const uint32_t BEEP_MIN = 250, BEEP_MAX = 800;    // ms
const uint32_t GAP_MIN  = 250, GAP_MAX  = 800;    // ms between beeps
const uint32_t PAUSE_MIN = 1000, PAUSE_MAX = 2300;  // ms after the third beep
const int      CYCLES_FOR_ALARM = 2;
const uint32_t MIC_CLEAR_MS = 15000;    // no horn for this long = cleared

I2SClass micI2s;
bool micOk = false;
bool micAlarmState = false;
float micLastRatio = 0, micLastRms = 0;

static bool toneOn = false;
static int toneRun = 0, quietRun = 0;
static uint32_t segStart = 0, lastToneAt = 0;
static int pulses = 0, cycles = 0;

void micInit() {
  micI2s.setPins(MIC_BCLK_PIN, MIC_WS_PIN, -1, MIC_SD_PIN);
  micOk = micI2s.begin(I2S_MODE_STD, MIC_RATE, I2S_DATA_BIT_WIDTH_32BIT,
                       I2S_SLOT_MODE_MONO, I2S_STD_SLOT_LEFT);
  Serial.println(micOk ? "Mic: ready" : "Mic: NOT FOUND - check wiring");
}

static float goertzel(const float *x, int n, float freq) {
  float k = 2.0f * cosf(2.0f * PI * freq / MIC_RATE);
  float s1 = 0, s2 = 0;
  for (int i = 0; i < n; i++) {
    float s = x[i] + k * s1 - s2;
    s2 = s1; s1 = s;
  }
  return s1 * s1 + s2 * s2 - k * s1 * s2;
}

// Timing state machine for the temporal-3 pattern.
static void micEdge(bool nowOn, uint32_t now) {
  uint32_t len = now - segStart;
  if (!nowOn) {                       // a beep just ended
    if (len >= BEEP_MIN && len <= BEEP_MAX) pulses++;
    else { pulses = 0; cycles = 0; }
  } else {                            // a gap just ended
    if (pulses == 3 && len >= PAUSE_MIN && len <= PAUSE_MAX) { cycles++; pulses = 0; }
    else if (pulses > 0 && pulses < 3 && len >= GAP_MIN && len <= GAP_MAX) { /* mid-cycle */ }
    else if (pulses != 0) { pulses = 0; cycles = 0; }
  }
  segStart = now;
  if (cycles >= CYCLES_FOR_ALARM && !micAlarmState) {
    micAlarmState = true;
    Serial.println("Mic: temporal-3 smoke alarm pattern detected");
  }
}

// Call often from loop(). Non-blocking: only reads when a full block is waiting.
void micPoll() {
  if (!micOk || micI2s.available() < (int)(MIC_BLOCK * 4)) return;
  static int32_t raw[MIC_BLOCK];
  static float x[MIC_BLOCK];
  micI2s.readBytes((char *)raw, sizeof(raw));

  float mean = 0;
  for (int i = 0; i < MIC_BLOCK; i++) { x[i] = (float)(raw[i] >> 14); mean += x[i]; }
  mean /= MIC_BLOCK;
  float energy = 0;
  for (int i = 0; i < MIC_BLOCK; i++) { x[i] -= mean; energy += x[i] * x[i]; }
  float rms = sqrtf(energy / MIC_BLOCK);

  float best = 0;
  for (float f : MIC_TONES) best = max(best, goertzel(x, MIC_BLOCK, f));
  float ratio = energy > 0 ? best / (0.5f * MIC_BLOCK * energy) : 0;
  micLastRatio = ratio; micLastRms = rms;

  bool tone = rms > MIC_MIN_RMS && ratio > MIC_TONE_RATIO;
  uint32_t now = millis();
  if (tone) { toneRun++; quietRun = 0; lastToneAt = now; } else { quietRun++; toneRun = 0; }

  if (!toneOn && toneRun >= 2) { toneOn = true;  micEdge(true, now); }
  if (toneOn && quietRun >= 2) { toneOn = false; micEdge(false, now); }

  if (!toneOn && now - segStart > PAUSE_MAX + 500) { pulses = 0; cycles = 0; }
  if (micAlarmState && now - lastToneAt > MIC_CLEAR_MS) {
    micAlarmState = false;
    Serial.println("Mic: alarm sound stopped");
  }
}

bool micAlarm() { return micAlarmState; }
