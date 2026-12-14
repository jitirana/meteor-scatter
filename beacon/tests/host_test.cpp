// Host test of PU7NOW_Beacon.ino: compiles the sketch on a PC with stub Arduino
// headers (beacon/tests/stubs) and checks the logic that does not need hardware.
//   sh beacon/tests/run.sh        (must end with "all tests passed")
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <string>

#include "Arduino.h"
#include "SoftwareSerial.h"
#include "Wire.h"

// ---- stubs ---------------------------------------------------------------
static uint32_t fake_ms = 1000;
static int pins[32];
static uint8_t regs[256];
static int i2c_n = 0;
static uint8_t i2c_buf[2];
static bool i2c_present = true;

void digitalWrite(uint8_t pin, uint8_t v) { pins[pin] = v; }
void pinMode(uint8_t, uint8_t) {}
uint32_t millis() { return fake_ms; }
void delay(uint32_t ms) { fake_ms += ms; }
void SerialT::begin(long) {}
template <class T> void SerialT::print(T) {}
template <class T> void SerialT::println(T) {}
void SerialT::print(uint32_t, int) {}
void SerialT::println() {}
SerialT Serial;
SoftwareSerial::SoftwareSerial(uint8_t, uint8_t) {}
void SoftwareSerial::begin(long) {}
int SoftwareSerial::available() { return 0; }
int SoftwareSerial::read() { return 0; }
bool SoftwareSerial::listen() { return true; }
bool SoftwareSerial::stopListening() { return true; }
void TwoWire::begin() {}
void TwoWire::setClock(uint32_t) {}
void TwoWire::beginTransmission(uint8_t addr) { assert(addr == 0x60); i2c_n = 0; }
size_t TwoWire::write(uint8_t b) { if (i2c_n < 2) i2c_buf[i2c_n++] = b; return 1; }
uint8_t TwoWire::endTransmission() {
  if (!i2c_present) return 2;
  assert(i2c_n == 2);
  regs[i2c_buf[0]] = i2c_buf[1];
  return 0;
}
TwoWire Wire;

#include "../PU7NOW_Beacon/PU7NOW_Beacon.ino"

// ---- helpers ---------------------------------------------------------------
// Reference Morse written independently of the sketch's bit table.
static const char *REF_LETTERS[26] = {
  ".-", "-...", "-.-.", "-..", ".", "..-.", "--.", "....", "..", ".---", "-.-", ".-..", "--",
  "-.", "---", ".--.", "--.-", ".-.", "...", "-", "..-", "...-", ".--", "-..-", "-.--", "--.."};
static const char *REF_DIGITS[10] = {
  "-----", ".----", "..---", "...--", "....-", ".....", "-....", "--...", "---..", "----."};

static std::string decode(uint8_t code) {
  std::string s;
  int top = 7;
  while (top > 0 && !(code & (1 << top))) top--;
  for (int b = top - 1; b >= 0; b--) s += (code & (1 << b)) ? '-' : '.';
  return s;
}

static const char *refCode(char c) {
  if (c >= 'A' && c <= 'Z') return REF_LETTERS[c - 'A'];
  if (c >= '0' && c <= '9') return REF_DIGITS[c - '0'];
  if (c == '/') return "-..-.";
  return "";
}

// Key timeline in dit units built from the reference table: '1' down, '0' up.
static std::string refTimeline(const char *msg) {
  std::string t;
  for (const char *p = msg; *p; p++) {
    if (*p == ' ') { t += "0000"; continue; }
    const char *code = refCode(*p);
    for (size_t i = 0; code[i]; i++) {
      t += code[i] == '-' ? "111" : "1";
      t += code[i + 1] ? "0" : "000";
    }
  }
  return t;
}

static void withChecksum(char *s) {
  unsigned char c = 0;
  char *p = s + 1;
  while (*p != '*') c ^= (unsigned char)*p++;
  sprintf(p + 1, "%02X", c);
}

static void feedRmc(const char *hhmmss, char status = 'A') {
  char line[100];
  sprintf(line, "$GPRMC,%s.00,%c,0636.00,S,03903.60,W,0.0,0.0,141226,,,A*", hhmmss, status);
  withChecksum(line);
  processNmeaLine(line);
}

// Frequency the Si5351 really makes from the registers (decoded P1/P2/P3).
static double decodeRatio(int base) {
  uint32_t p3 = ((uint32_t)regs[base] << 8) | regs[base + 1] | ((uint32_t)(regs[base + 5] & 0xF0) << 12);
  uint32_t p1 = ((uint32_t)(regs[base + 2] & 3) << 16) | ((uint32_t)regs[base + 3] << 8) | regs[base + 4];
  uint32_t p2 = ((uint32_t)(regs[base + 5] & 0x0F) << 16) | ((uint32_t)regs[base + 6] << 8) | regs[base + 7];
  return (p1 + 512.0 + (double)p2 / p3) / 128.0;
}

static double outputHz(uint32_t xtal) {
  return xtal * decodeRatio(26) / decodeRatio(42);
}

// ---- tests -------------------------------------------------------------------
static void test_morse_table() {
  for (char c = 'A'; c <= 'Z'; c++) assert(decode(morseCode(c)) == refCode(c));
  for (char c = '0'; c <= '9'; c++) assert(decode(morseCode(c)) == refCode(c));
  assert(decode(morseCode('/')) == "-..-.");
  assert(morseCode('a') == morseCode('A'));
  assert(morseCode('?') == 0);
}

static void test_id_timeline() {
  const char *msg = ID_TEXT;
  assert(strcmp(msg, "VVV DE PU7NOW/B HI03LJ") == 0);
  std::string ref = refTimeline(msg);
  uint32_t total = 0;
  morseKeyAt(msg, 0, total);
  assert(total == ref.size());
  for (uint32_t u = 0; u < total + 5; u++) {
    bool want = u < ref.size() && ref[u] == '1';
    assert(morseKeyAt(msg, u, total) == want);
  }
  // 12 WPM: 100 ms per dit; the ID must fit well inside the 2-minute period
  assert(DIT_MS == 100);
  assert(idLengthMs() == total * 100);
  assert(idLengthMs() > 15000 && idLengthMs() < 40000);
}

static void test_period_shape() {
  uint32_t id = idLengthMs();
  assert(!keyDownAt(0) && !keyDownAt(ID_GAP_MS - 1));
  assert(keyDownAt(ID_GAP_MS));                       // first dit of V
  assert(!keyDownAt(ID_GAP_MS + DIT_MS));             // gap after it
  assert(!keyDownAt(ID_GAP_MS + id));                 // gap after the ID
  assert(!keyDownAt(2 * ID_GAP_MS + id - 1));
  assert(keyDownAt(2 * ID_GAP_MS + id));              // steady carrier
  assert(keyDownAt(ID_PERIOD_S * 1000UL - 1));
  uint32_t down = 0;
  for (uint32_t ms = 0; ms < ID_PERIOD_S * 1000UL; ms += 10) down += keyDownAt(ms);
  assert(down * 10 > ID_PERIOD_S * 1000UL * 8 / 10);   // carrier > 80 % of the time
}

static void test_window() {
  // 00-08 local, UTC-3: 03:00-11:00 UTC
  assert(!inWindow(2 * 3600 + 3599));
  assert(inWindow(3 * 3600));
  assert(inWindow(10 * 3600 + 3599));
  assert(!inWindow(11 * 3600));
  assert(!inWindow(20 * 3600));
}

static void test_si5351_plan() {
  const uint32_t xtals[] = {25000000UL, 27000000UL, 25000123UL, 24999871UL};
  const uint32_t freqs[] = {50067000UL, 50069000UL, 50060000UL, 50080000UL};
  for (uint32_t x : xtals) {
    for (uint32_t f : freqs) {
      uint8_t pll[8], ms[8];
      si5351Plan(x, f, pll, ms);
      memcpy(regs + 26, pll, 8);
      memcpy(regs + 42, ms, 8);
      uint16_t d = si5351Divider(f);
      assert(d % 2 == 0 && d >= 8);
      assert(fabs(decodeRatio(42) - d) < 1e-9);            // integer MultiSynth
      double vco = x * decodeRatio(26);
      assert(vco > 600e6 && vco < 900e6);
      assert(fabs(outputHz(x) - f) < 1.0);                 // better than 1 Hz
    }
  }
}

static void test_init_and_sequencing() {
  memset(regs, 0, sizeof(regs));
  memset(pins, 0, sizeof(pins));
  assert(si5351Init());
  assert(regs[3] == 0xFF && regs[16] == 0x80 && regs[183] == CRYSTAL_LOAD && regs[177] == 0x20);
  assert(fabs(outputHz(XTAL_HZ) - TX_HZ) < 1.0);

  // no GPS: nothing on the air
  fake_ms = 10000;
  for (int i = 0; i < 50; i++) { loop(); fake_ms += 100; }
  assert(!txActive && pins[PTT_PIN] == 0 && pins[KEY_PIN] == 0 && regs[3] == 0xFF);

  // fix at 02:59:58 UTC (23:59 local): still outside the window
  feedRmc("025958");
  loop();
  assert(!txActive && regs[3] == 0xFF);

  // the window opens at 03:00:00 UTC
  fake_ms += 2000;
  loop();
  assert(txActive && pins[PTT_PIN] == 1 && regs[3] == 0xFE && regs[16] == (0x4C | CLK0_DRIVE));
  assert(pins[KEY_PIN] == 0);                              // ID gap at the start of the period
  fake_ms += ID_GAP_MS + 5;
  loop();
  assert(pins[KEY_PIN] == 1 && pins[LED_PIN] == 1);        // first dit

  // a lost GPS keeps the schedule for GPS_HOLDOVER_MS, then stops
  feedRmc("030010", 'V');
  fake_ms += 30UL * 60UL * 1000UL;
  loop();
  assert(txActive);
  fake_ms += 31UL * 60UL * 1000UL;
  loop();
  assert(!txActive && pins[PTT_PIN] == 0 && pins[KEY_PIN] == 0 && regs[3] == 0xFF && regs[16] == 0x80);

  // GPS back at 10:59:59 UTC, then the window closes at 11:00:00
  feedRmc("105959");
  loop();
  assert(txActive);
  fake_ms += 1000;
  loop();
  assert(!txActive && pins[PTT_PIN] == 0 && regs[3] == 0xFF);

  // the Si5351 missing is reported
  i2c_present = false;
  assert(!si5351Init());
  i2c_present = true;
}

int main() {
  test_morse_table();
  test_id_timeline();
  test_period_shape();
  test_window();
  test_si5351_plan();
  test_init_and_sequencing();
  printf("all tests passed\n");
  return 0;
}
