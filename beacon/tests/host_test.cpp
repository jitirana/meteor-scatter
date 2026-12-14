// Host test of PU7NOW_Beacon.ino: compiles the sketch on a PC with stub Arduino
// headers (beacon/tests/stubs) and checks the logic that does not need hardware.
// run.sh builds it three times, with -DTIME_SOURCE=0 (none), 1 (DS3231) and 2 (GPS).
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
static uint8_t regs[256];                 // Si5351
static bool i2c_present = true;           // Si5351 answers
static bool rtc_present = true;           // DS3231 answers
static uint8_t cur_addr = 0;
static int cur_n = 0;
static uint8_t cur_ptr = 0;
// fake DS3231: time of day advances with fake_ms
static uint32_t ds_base_sec = 0, ds_base_ms = 0;
static uint8_t ds_status = 0x80;          // OSF set: never set since power loss
static uint8_t ds_hour_raw = 0xFF;        // != 0xFF: force this raw hour register (12 h test)
static std::string serial_in;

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
static uint8_t bcd(uint32_t v) { return (uint8_t)(((v / 10) << 4) | (v % 10)); }
static uint8_t unbcd(uint8_t v) { return (uint8_t)((v >> 4) * 10 + (v & 15)); }
static uint32_t ds_now() { return (ds_base_sec + (fake_ms - ds_base_ms) / 1000) % 86400; }
static uint8_t ds_read(uint8_t reg) {
  uint32_t t = ds_now();
  if (reg == 0) return bcd(t % 60);
  if (reg == 1) return bcd((t / 60) % 60);
  if (reg == 2) return ds_hour_raw != 0xFF ? ds_hour_raw : bcd(t / 3600);
  if (reg == 0x0F) return ds_status;
  return 0;
}
static uint8_t ds_set[3];
void TwoWire::beginTransmission(uint8_t addr) { assert(addr == 0x60 || addr == 0x68); cur_addr = addr; cur_n = 0; }
size_t TwoWire::write(uint8_t b) {
  if (cur_n == 0) cur_ptr = b;
  else if (cur_addr == 0x60) regs[cur_ptr++] = b;
  else {
    if (cur_ptr <= 2) ds_set[cur_ptr] = b;
    if (cur_ptr == 2) {                     // seconds, minutes, hours written
      ds_base_sec = unbcd(ds_set[2]) * 3600 + unbcd(ds_set[1]) * 60 + unbcd(ds_set[0]);
      ds_base_ms = fake_ms;
      ds_hour_raw = 0xFF;
    }
    if (cur_ptr == 0x0F) ds_status = b;
    cur_ptr++;
  }
  cur_n++;
  return 1;
}
uint8_t TwoWire::endTransmission() {
  if (cur_addr == 0x60 && !i2c_present) return 2;
  if (cur_addr == 0x68 && !rtc_present) return 2;
  return 0;
}
uint8_t TwoWire::requestFrom(uint8_t addr, uint8_t n) {
  assert(addr == 0x68);
  return rtc_present ? n : 0;
}
int TwoWire::read() { return ds_read(cur_ptr++); }
TwoWire Wire;
int SerialT::available() { return (int)serial_in.size(); }
int SerialT::read() { char c = serial_in[0]; serial_in.erase(0, 1); return c; }
static inline void type(const char *s) { serial_in += s; }
void loop();
static inline void run_for(uint32_t ms) {          // loop() every 10 ms
  for (uint32_t t = 0; t < ms; t += 10) { loop(); fake_ms += 10; }
}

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

static inline void feedRmc(const char *hhmmss, char status = 'A') {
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
  if (TIME_SOURCE == TIME_NONE) {            // no clock: always "in the window"
    assert(inWindow(0) && inWindow(12 * 3600));
    return;
  }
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

static void check_si5351_init() {
  memset(regs, 0, sizeof(regs));
  assert(si5351Init());
  assert(regs[3] == 0xFF && regs[16] == 0x80 && regs[183] == CRYSTAL_LOAD && regs[177] == 0x20);
  assert(fabs(outputHz(XTAL_HZ) - TX_HZ) < 1.0);
  i2c_present = false;
  assert(!si5351Init());
  i2c_present = true;
  assert(si5351Init());
}

#if TIME_SOURCE == TIME_GPS
static void test_init_and_sequencing() {
  memset(pins, 0, sizeof(pins));
  check_si5351_init();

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

}
#endif

#if TIME_SOURCE == TIME_RTC
static void test_init_and_sequencing() {
  memset(pins, 0, sizeof(pins));
  check_si5351_init();
  // DS3231 never set (oscillator-stop flag): no TX
  fake_ms = 10000;
  run_for(3000);
  assert(!txActive && pins[PTT_PIN] == 0 && regs[3] == 0xFF);

  // bad command is refused, good one sets 02:59:58 UTC and clears OSF
  type("T 25:00:00\n");
  run_for(100);
  assert(ds_status == 0x80);
  type("T 02:59:58\r\n");
  run_for(100);
  assert(ds_status == 0 && ds_now() == 2 * 3600 + 59 * 60 + 58);
  run_for(1000);                             // anchors at the next RTC second
  assert(!txActive);
  uint32_t ms = 0;
  assert(utcNowMs(ms));
  uint32_t truth = (ds_base_sec * 1000 + (fake_ms - ds_base_ms)) % DAY_MS;
  assert(ms + 30 >= truth && ms <= truth + 30);          // millis() clock within 30 ms
  run_for(1500);                             // 03:00:00 UTC = 00:00 local
  assert(txActive && pins[PTT_PIN] == 1 && regs[3] == 0xFE);
  // the key follows the ID cycle of the RTC time (checked over 3 s of the ID)
  int downs = 0;
  for (int i = 0; i < 300; i++) {
    fake_ms += 10;
    loop();                                  // same fake_ms for the sketch and the check
    assert(utcNowMs(ms));
    bool want = keyDownAt(ms % (ID_PERIOD_S * 1000UL));
    assert(pins[KEY_PIN] == (want ? 1 : 0));
    downs += pins[KEY_PIN];
  }
  assert(downs > 50 && downs < 250);         // dits and dahs, not a steady carrier

  // DS3231 unplugged: TX stops after RTC_FAIL_MS
  rtc_present = false;
  run_for(RTC_FAIL_MS - 500);
  assert(txActive);
  run_for(1000);
  assert(!txActive && pins[PTT_PIN] == 0 && pins[KEY_PIN] == 0 && regs[3] == 0xFF);
  rtc_present = true;

  // a 12 h-mode hour register (03 PM) is read as 15 h: outside the window
  ds_hour_raw = 0x40 | 0x20 | 0x03;
  run_for(2500);
  assert(utcNowMs(ms) && ms / 3600000UL == 15 && !txActive);
  ds_hour_raw = 0xFF;

  // window closes at 11:00:00 UTC
  type("T 10:59:58\n");
  run_for(1500);
  assert(txActive);
  run_for(1500);
  assert(!txActive && regs[3] == 0xFF);
}
#endif

#if TIME_SOURCE == TIME_NONE
static void test_init_and_sequencing() {
  memset(pins, 0, sizeof(pins));
  check_si5351_init();
  fake_ms = 0;
  loop();                                    // on the air at once, no clock needed
  assert(txActive && pins[PTT_PIN] == 1 && regs[3] == 0xFE);
  fake_ms = ID_GAP_MS + 5;
  loop();
  assert(pins[KEY_PIN] == 1);
  fake_ms = 2 * ID_GAP_MS + idLengthMs() + 100;
  loop();
  assert(pins[KEY_PIN] == 1);                // steady carrier
  fake_ms = 20UL * 3600UL * 1000UL;          // any hour: still on
  loop();
  assert(txActive);
}
#endif

int main() {
  test_morse_table();
  test_id_timeline();
  test_period_shape();
  test_window();
  test_si5351_plan();
  test_init_and_sequencing();
  printf("time source %d: ok\n", TIME_SOURCE);
  return 0;
}
