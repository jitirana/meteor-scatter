// =====================================================
// PU7NOW/B - 6 m CW beacon for meteor scatter (meteor-scatter phase 2)
// v0.1.0
// Arduino Nano + Si5351 (CLK0) + GPS NEO-6M (time only)
//
// Each ID_PERIOD_S (aligned to UTC): ID_GAP_MS key up, the ID in CW
// ("VVV DE PU7NOW/B HI03LJ"), ID_GAP_MS key up, then a steady carrier until
// the next period. A meteor reflects the carrier for 0.1-few seconds; the
// steady carrier is what the distant receiver measures.
// It transmits only inside the daily window (local hours) and only with a
// known time (GPS fix, then GPS_HOLDOVER_MS without one).
//
// Outputs:
//   KEY_PIN  HIGH = key down. Drives the soft-keying stage (RC-shaped supply
//            of the driver) so the CW has no key clicks. Never key the Si5351
//            output on and off directly: hard keying spreads clicks over the band.
//   PTT_PIN  HIGH = transmitting. Keys the external linear amplifier (and its
//            relay) PTT_LEAD_MS before any RF and releases it PTT_TAIL_MS after.
// The Si5351 runs only while transmitting; outside, CLK0 is powered down.
//
// Licence (PU7NOW, class C, beacon): 6 m CW, at most 100 W at the TX output.
// Keep the 6 m low-pass filter between the amplifier and the antenna.
// =====================================================

#include <Arduino.h>
#include <SoftwareSerial.h>
#include <Wire.h>
#include <stdlib.h>
#include <string.h>

// =====================================================
// CONFIGURATION (edit here)
// =====================================================

#define CALLSIGN        "PU7NOW/B"
#define LOCATOR         "HI03LJ"            // Cedro-CE (-6.60, -39.06)
#define ID_TEXT         "VVV DE " CALLSIGN " " LOCATOR

// Transmit frequency (Hz). Beacon segment 50.060-50.080 MHz.
#define TX_HZ           50067000UL          // planned final: 50069000

// Si5351 crystal (25 or 27 MHz module), calibration constant.
// After a test: XTAL_HZ_new = XTAL_HZ * (measured Hz / TX_HZ)
#define XTAL_HZ         25000000UL
#define CRYSTAL_LOAD    0xD2                // register 183: 0x52 = 6 pF, 0x92 = 8 pF, 0xD2 = 10 pF
#define CLK0_DRIVE      0                   // 0 = 2 mA, 1 = 4 mA, 2 = 6 mA, 3 = 8 mA

// CW
#define WPM             12
#define ID_PERIOD_S     120UL               // one ID every 2 minutes (UTC-aligned)
#define ID_GAP_MS       500UL               // key up before and after the ID

// Daily window in LOCAL hours [START, END). START == END: 24 h.
#define UTC_OFFSET_H    (-3)                // America/Fortaleza
#define WINDOW_START_H  0
#define WINDOW_END_H    8

// Time source. REQUIRE_GPS 0 = bench test without GPS (the clock starts at
// 00:00:00 UTC at power-on); never leave 0 on the air.
#define REQUIRE_GPS     1
#define GPS_HOLDOVER_MS (60UL * 60UL * 1000UL)   // keep the schedule this long without GPS

// Amplifier sequencing
#define PTT_LEAD_MS     50UL
#define PTT_TAIL_MS     50UL
#define SHAPE_MS        20UL                // wait for the keyed supply to fall before RF off

// =====================================================
// PINS
// =====================================================

#define GPS_RX_PIN      4                   // GPS TX -> Nano D4 (as in the WTS)
#define GPS_TX_PIN      5
#define GPS_BAUD        9600
#define KEY_PIN         6
#define PTT_PIN         7
#define LED_PIN         13
// Si5351: SDA = A4, SCL = A5, address 0x60

#define SI5351_ADDR     0x60
#define DAY_MS          86400000UL
#define DIT_MS          (1200UL / WPM)

static_assert(WPM >= 5 && WPM <= 30, "WPM must be 5..30");
static_assert(CLK0_DRIVE >= 0 && CLK0_DRIVE <= 3, "CLK0_DRIVE must be 0..3");
static_assert(TX_HZ >= 50000000UL && TX_HZ <= 50100000UL,
              "TX_HZ outside the 6 m CW/beacon segment 50.000-50.100 MHz");
static_assert(DAY_MS % (ID_PERIOD_S * 1000UL) == 0, "ID_PERIOD_S must divide the day");

// =====================================================
// MORSE
// =====================================================

// One byte per character: a leading 1 bit, then the elements from the most
// significant bit down, 0 = dit, 1 = dah. 'A' .- = 0b101.
const uint8_t MORSE_LETTERS[26] = {
  5, 24, 26, 12, 2, 18, 14, 16, 4, 23, 13, 20, 7,      // A-M
  6, 15, 22, 29, 10, 8, 3, 9, 17, 11, 25, 27, 28       // N-Z
};
const uint8_t MORSE_DIGITS[10] = {63, 47, 39, 35, 33, 32, 48, 56, 60, 62};
const uint8_t MORSE_SLASH = 50;

uint8_t morseCode(char c) {
  if (c >= 'a' && c <= 'z') c = c - 'a' + 'A';
  if (c >= 'A' && c <= 'Z') return MORSE_LETTERS[c - 'A'];
  if (c >= '0' && c <= '9') return MORSE_DIGITS[c - '0'];
  if (c == '/') return MORSE_SLASH;
  return 0;
}

// Walks the message in dit units: dit 1 on, dah 3 on, 1 off between elements,
// 3 off between characters, 7 off between words. Returns whether the key is
// down at 'unit'; 'total' gets the message length in units.
bool morseKeyAt(const char *msg, uint32_t unit, uint32_t &total) {
  uint32_t pos = 0;
  bool down = false;
  bool found = false;
  for (const char *p = msg; *p; p++) {
    if (*p == ' ') {                                 // 3 already added after the last character
      if (!found && unit < pos + 4) { down = false; found = true; }
      pos += 4;
      continue;
    }
    uint8_t code = morseCode(*p);
    if (code == 0) continue;
    int8_t top = 7;
    while (top > 0 && !(code & (1 << top))) top--;
    for (int8_t b = top - 1; b >= 0; b--) {
      uint8_t len = (code & (1 << b)) ? 3 : 1;
      if (!found && unit < pos + len) { down = true; found = true; }
      pos += len;
      uint8_t gap = (b > 0) ? 1 : 3;
      if (!found && unit < pos + gap) { down = false; found = true; }
      pos += gap;
    }
  }
  total = pos;
  return found ? down : false;
}

uint32_t idLengthMs() {
  uint32_t total;
  morseKeyAt(ID_TEXT, 0, total);
  return total * DIT_MS;
}

// Key state at msInPeriod: gap, ID, gap, steady carrier.
bool keyDownAt(uint32_t msInPeriod) {
  if (msInPeriod < ID_GAP_MS) return false;
  uint32_t t = msInPeriod - ID_GAP_MS;
  uint32_t total;
  if (t < idLengthMs()) return morseKeyAt(ID_TEXT, t / DIT_MS, total);
  t -= idLengthMs();
  return t >= ID_GAP_MS;
}

// =====================================================
// SCHEDULE
// =====================================================

bool inWindow(uint32_t utcSeconds) {
  if (WINDOW_START_H == WINDOW_END_H) return true;
  int8_t h = (int8_t)(((int32_t)(utcSeconds / 3600UL) + 24 + UTC_OFFSET_H) % 24);
  if (WINDOW_START_H < WINDOW_END_H) return h >= WINDOW_START_H && h < WINDOW_END_H;
  return h >= WINDOW_START_H || h < WINDOW_END_H;
}

// =====================================================
// SI5351 (own minimal driver: PLL A -> MultiSynth 0 -> CLK0)
// =====================================================

// Integer, even output divider that puts PLL A near 750 MHz (600-900 MHz).
uint16_t si5351Divider(uint32_t fout) {
  uint32_t d = (750000000UL + fout / 2) / fout;
  if (d & 1) d = (fout * (d - 1) >= 600000000UL) ? d - 1 : d + 1;
  return (uint16_t)d;
}

// 8 registers of a divider a + b/c in the Si5351 P1/P2/P3 layout.
void si5351Params(uint32_t a, uint32_t b, uint32_t c, uint8_t r[8]) {
  uint32_t f = (uint32_t)((128ULL * b) / c);
  uint32_t p1 = 128UL * a + f - 512UL;
  uint32_t p2 = 128UL * b - c * f;
  uint32_t p3 = c;
  r[0] = (p3 >> 8) & 0xFF;
  r[1] = p3 & 0xFF;
  r[2] = (p1 >> 16) & 0x03;
  r[3] = (p1 >> 8) & 0xFF;
  r[4] = p1 & 0xFF;
  r[5] = ((p3 >> 12) & 0xF0) | ((p2 >> 16) & 0x0F);
  r[6] = (p2 >> 8) & 0xFF;
  r[7] = p2 & 0xFF;
}

// PLL A (registers 26-33) and MultiSynth 0 (registers 42-49) for fout.
void si5351Plan(uint32_t xtal, uint32_t fout, uint8_t pll[8], uint8_t ms[8]) {
  const uint32_t C = 1048575UL;
  uint16_t d = si5351Divider(fout);
  uint64_t vco = (uint64_t)fout * d;
  uint32_t a = (uint32_t)(vco / xtal);
  uint64_t rem = vco - (uint64_t)a * xtal;
  uint32_t b = (uint32_t)((rem * C + xtal / 2) / xtal);
  if (b >= C) { a++; b = 0; }
  si5351Params(a, b, C, pll);
  si5351Params(d, 0, 1, ms);
}

bool si5351Write(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(SI5351_ADDR);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

bool si5351Init() {
  bool ok = si5351Write(3, 0xFF);                  // all outputs disabled
  for (uint8_t reg = 16; reg <= 23; reg++) si5351Write(reg, 0x80);   // all powered down
  si5351Write(183, CRYSTAL_LOAD);
  si5351Write(15, 0x00);                           // PLLs from the crystal
  uint8_t pll[8], ms[8];
  si5351Plan(XTAL_HZ, TX_HZ, pll, ms);
  for (uint8_t i = 0; i < 8; i++) si5351Write(26 + i, pll[i]);
  for (uint8_t i = 0; i < 8; i++) si5351Write(42 + i, ms[i]);
  si5351Write(177, 0x20);                          // reset PLL A
  return ok;
}

// CLK0 on: integer mode, PLL A, MultiSynth 0 source, drive CLK0_DRIVE.
void rfOn() {
  si5351Write(16, 0x4C | CLK0_DRIVE);
  si5351Write(3, 0xFE);
}

void rfOff() {
  si5351Write(3, 0xFF);
  si5351Write(16, 0x80);
}

// =====================================================
// GPS (NMEA RMC, as in the WTS sketch)
// =====================================================

SoftwareSerial gpsSerial(GPS_RX_PIN, GPS_TX_PIN);
char nmeaLine[100];
uint8_t nmeaIndex = 0;

bool timeSeen = false;            // a valid RMC since power-on
uint32_t rmcSecondsOfDay = 0;
uint32_t lastRmcMs = 0;
uint8_t satellites = 0;

bool parseUtcTime(const char *field, uint32_t &seconds) {
  if (strlen(field) < 6) return false;
  for (uint8_t i = 0; i < 6; i++) {
    if (field[i] < '0' || field[i] > '9') return false;
  }
  uint8_t hour   = (field[0] - '0') * 10 + (field[1] - '0');
  uint8_t minute = (field[2] - '0') * 10 + (field[3] - '0');
  uint8_t second = (field[4] - '0') * 10 + (field[5] - '0');
  if (hour > 23 || minute > 59 || second > 59) return false;
  seconds = (uint32_t)hour * 3600UL + (uint32_t)minute * 60UL + second;
  return true;
}

bool validNmeaChecksum(char *line) {
  if (line[0] != '$') return false;
  char *asterisk = strchr(line, '*');
  if (asterisk == NULL || strlen(asterisk + 1) < 2) return false;
  uint8_t checksum = 0;
  for (char *p = line + 1; p < asterisk; p++) checksum ^= (uint8_t)(*p);
  return checksum == (uint8_t)strtoul(asterisk + 1, NULL, 16);
}

// Split on commas keeping empty fields ("a,,b" -> "a", "", "b").
uint8_t splitFields(char *line, char *fields[], uint8_t maxFields) {
  uint8_t count = 0;
  char *p = line;
  fields[count++] = p;
  while (*p && count < maxFields) {
    if (*p == ',' || *p == '*') {
      *p = '\0';
      fields[count++] = p + 1;
    }
    p++;
  }
  return count;
}

void processNmeaLine(char *line) {
  if (!validNmeaChecksum(line)) return;
  char *fields[16];
  if (strncmp(line + 3, "GGA", 3) == 0) {
    if (splitFields(line, fields, 16) >= 8) satellites = atoi(fields[7]);
    return;
  }
  if (strncmp(line + 3, "RMC", 3) != 0) return;
  if (splitFields(line, fields, 16) < 10 || fields[2][0] != 'A') return;
  uint32_t seconds;
  if (!parseUtcTime(fields[1], seconds)) return;
  rmcSecondsOfDay = seconds;
  lastRmcMs = millis();
  timeSeen = true;
}

void readGPS() {
  while (gpsSerial.available()) {
    char c = gpsSerial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      nmeaLine[nmeaIndex] = '\0';
      if (nmeaIndex > 6) processNmeaLine(nmeaLine);
      nmeaIndex = 0;
    } else if (nmeaIndex < sizeof(nmeaLine) - 1) {
      nmeaLine[nmeaIndex++] = c;
    } else {
      nmeaIndex = 0;
    }
  }
}

// UTC milliseconds of the day; false when the time is not known.
bool utcNowMs(uint32_t &ms) {
  uint32_t now = millis();
  if (!timeSeen) {
#if REQUIRE_GPS
    return false;
#else
    ms = now % DAY_MS;
    return true;
#endif
  }
  uint32_t age = (uint32_t)(now - lastRmcMs);
  if (age > GPS_HOLDOVER_MS) return false;
  ms = (rmcSecondsOfDay * 1000UL + age) % DAY_MS;
  return true;
}

// =====================================================
// TRANSMITTER
// =====================================================

bool txActive = false;
bool keyState = false;
uint32_t lastStatusMs = 0;

void setKey(bool down) {
  if (down == keyState) return;
  keyState = down;
  digitalWrite(KEY_PIN, down ? HIGH : LOW);
  digitalWrite(LED_PIN, down ? HIGH : LOW);
}

void startTx() {
  digitalWrite(PTT_PIN, HIGH);                    // amplifier relay first
  delay(PTT_LEAD_MS);
  rfOn();
  txActive = true;
  Serial.println(F("TX ligado (janela do beacon)"));
}

void stopTx() {
  setKey(false);
  delay(SHAPE_MS);
  rfOff();
  delay(PTT_TAIL_MS);
  digitalWrite(PTT_PIN, LOW);
  txActive = false;
  Serial.println(F("TX desligado"));
}

void print2(uint32_t v) {
  if (v < 10) Serial.print('0');
  Serial.print(v);
}

void printStatus(bool known, uint32_t ms) {
  uint32_t now = millis();
  if ((uint32_t)(now - lastStatusMs) < 5000UL) return;
  lastStatusMs = now;
  if (!known) {
    Serial.println(F("Aguardando hora do GPS (sem TX)"));
    return;
  }
  uint32_t s = ms / 1000UL;
  Serial.print(F("UTC "));
  print2(s / 3600UL); Serial.print(':'); print2((s / 60UL) % 60UL); Serial.print(':'); print2(s % 60UL);
  Serial.print(F(" | Satelites: "));
  Serial.print(satellites);
  Serial.print(F(" | "));
  Serial.println(txActive ? F("TX no ar") : F("fora da janela"));
}

// =====================================================
// SETUP / LOOP
// =====================================================

void setup() {
  pinMode(KEY_PIN, OUTPUT);
  pinMode(PTT_PIN, OUTPUT);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(KEY_PIN, LOW);
  digitalWrite(PTT_PIN, LOW);
  digitalWrite(LED_PIN, LOW);

  Serial.begin(115200);
  gpsSerial.begin(GPS_BAUD);
  Wire.begin();
  Wire.setClock(100000UL);

  Serial.println(F("PU7NOW/B beacon 6 m v0.1.0"));
  Serial.print(F("Frequencia: "));
  Serial.println(TX_HZ);
  Serial.print(F("ID: "));
  Serial.println(ID_TEXT);
  if (!si5351Init()) Serial.println(F("ERRO: Si5351 nao responde (SDA A4, SCL A5)"));
  if (ID_GAP_MS * 2 + idLengthMs() >= ID_PERIOD_S * 1000UL) {
    Serial.println(F("ERRO: ID maior que ID_PERIOD_S"));
  }
}

void loop() {
  readGPS();
  uint32_t ms = 0;
  bool known = utcNowMs(ms);
  bool want = known && inWindow(ms / 1000UL);

  if (want && !txActive) startTx();
  if (!want && txActive) stopTx();
  if (txActive) setKey(keyDownAt(ms % (ID_PERIOD_S * 1000UL)));

  printStatus(known, ms);
}
