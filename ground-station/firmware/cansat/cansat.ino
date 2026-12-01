// =====================================================================
// CanSat flight software – MRCC 2027 (AAT x ISS)
//
// Paket telemetri format AAS dikirim 1 kali per detik lewat radio EBYTE E32
// (UART transparan) dan juga dicetak ke USB untuk uji di meja.
// Field tambahan tim ditaruh setelah ",," di akhir paket:
//   TEAM_ID,MISSION_TIME,PACKET_COUNT,MODE,STATE,ALTITUDE,TEMPERATURE,PRESSURE,
//   VOLTAGE,GYRO_R,GYRO_P,GYRO_Y,ACCEL_R,ACCEL_P,ACCEL_Y,MAG_R,MAG_P,MAG_Y,
//   GPS_TIME,GPS_ALTITUDE,GPS_LATITUDE,GPS_LONGITUDE,GPS_SATS,CMD_ECHO,,
//   CURRENT,HUMIDITY,GPS_SPEED,GPS_HEADING
// Field yang belum ada sensornya dikirim kosong (MAG: MPU6050 tidak punya
// magnetometer; CURRENT: belum ada INA219; VOLTAGE: kosong sampai VBAT_PIN diisi).
//
// Perintah dari ground station (lewat radio atau USB):
//   CMD,<TEAM_ID>,CX,ON|OFF        telemetri nyala/mati
//   CMD,<TEAM_ID>,ST,hh:mm:ss|GPS  set waktu misi
//   CMD,<TEAM_ID>,CAL              altitude = 0 di landasan
//   CMD,<TEAM_ID>,SIM,ENABLE|ACTIVATE|DISABLE
//   CMD,<TEAM_ID>,SIMP,<Pa>        tekanan simulasi (mode simulasi)
//   CMD,<TEAM_ID>,MEC,BUZZER,ON|OFF
//
// Library: Adafruit MPU6050, Adafruit BME280, Adafruit BMP280, TinyGPSPlus.
// Board: ESP32 Dev Module (ESP32 WROOM-32).
// =====================================================================

#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include <Preferences.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_BME280.h>
#include <Adafruit_BMP280.h>
#include <TinyGPSPlus.h>
#include <math.h>

// ---------------- konfigurasi ----------------
#define TEAM_ID "1000"            // ganti dengan Team ID dari panitia

#define PIN_SDA 21
#define PIN_SCL 22
#define GPS_RX 16                 // ESP32 RX2 <- TX modul GPS
#define GPS_TX 17                 // ESP32 TX2 -> RX modul GPS
#define E32_RX 26                 // ESP32 RX1 <- TXD E32
#define E32_TX 27                 // ESP32 TX1 -> RXD E32
#define E32_M0 32                 // M0 & M1 LOW = mode normal (transparan)
#define E32_M1 33
#define E32_AUX 25                // HIGH = modul siap menerima data
#define E32_BAUD 9600             // baud UART bawaan E32
#define SD_CS 5                   // SPI: SCK 18, MISO 19, MOSI 23
#define BUZZER_PIN 13             // buzzer aktif
#define VBAT_PIN -1               // pin ADC pembagi tegangan baterai, -1 = belum dipasang
#define VBAT_RATIO 3.0f           // (R1 + R2) / R2, mis. 20k + 10k -> 3.0

#define TELEMETRY_MS 1000         // 1 Hz sesuai aturan
#define SENSOR_MS 50              // sensor dibaca 20 Hz, dikirim rata-rata/terbaru
#define TEMP_WARN 45.0f           // masuk mode hemat (usulan, belum hasil uji)
#define TEMP_NORMAL 43.0f         // keluar mode hemat (selisih 2 °C supaya tidak bolak-balik)
#define LAUNCH_ALT 15.0f          // m di atas landasan -> dianggap meluncur
#define APOGEE_DROP 5.0f          // m di bawah puncak -> apogee terlewati
#define RELEASE_ALT 500.0f        // cek lagi dengan rulebook MRCC
#define LANDED_ALT 5.0f
#define LANDED_SECONDS 5

// Pemetaan sumbu MPU6050 ke badan CanSat (diambil dari cansatv3.py tim).
// CanSat Z = hidung. Harus rotasi murni: kalau mengubah tanda, ubah dua sekaligus.
const uint8_t AXIS_SOURCE[3] = {1, 2, 0};
const int8_t AXIS_SIGN[3] = {-1, 1, -1};

// ---------------- objek ----------------
Adafruit_MPU6050 mpu;
Adafruit_BME280 bme;
Adafruit_BMP280 bmp;
TinyGPSPlus gps;
Preferences prefs;
HardwareSerial GpsSerial(2);
HardwareSerial Radio(1);

enum Baro { BARO_NONE, BARO_BME280, BARO_BMP280 };
enum State { LAUNCH_PAD, ASCENT, APOGEE, DESCENT, RELEASE, LANDED };
const char *STATE_NAME[] = {"LAUNCH_PAD", "ASCENT", "APOGEE", "DESCENT", "RELEASE", "LANDED"};

// ---------------- keadaan ----------------
Baro baro = BARO_NONE;
bool mpuOk = false, sdOk = false;
uint8_t baroFails = 0;

// disimpan di flash supaya tetap benar setelah ESP32 restart di udara
uint32_t packetCount = 0;
State state = LAUNCH_PAD;
bool telemetryOn = false;
float refPressurePa = 101325.0f;  // tekanan landasan (CAL)
float maxAlt = 0;

bool simEnabled = false, simActive = false;
float simPressurePa = NAN;
bool powerSave = false;
bool buzzerManual = false;
char cmdEcho[32] = "";

// waktu misi
bool timeSet = false;
uint32_t timeBaseSec = 0, timeBaseMs = 0;

// nilai sensor terakhir (sudah dipetakan ke sumbu CanSat)
float acc[3] = {NAN, NAN, NAN}, gyr[3] = {NAN, NAN, NAN};
float tempC = NAN, pressurePa = NAN, humidity = NAN, altitude = NAN, vbat = NAN;
float altHistory[2] = {NAN, NAN};  // untuk kecepatan vertikal 1 detik
uint32_t lowSlowSince = 0;
bool apogeeSent = false;

File logFile;
uint32_t lastFlush = 0;
String usbLine, radioLine;

// ---------------- util ----------------
void persist() {
  prefs.putUInt("count", packetCount);
  prefs.putUChar("state", (uint8_t)state);
  prefs.putBool("cx", telemetryOn);
  prefs.putFloat("ref", refPressurePa);
  prefs.putFloat("max", maxAlt);
}

void loadPersisted() {
  packetCount = prefs.getUInt("count", 0);
  state = (State)prefs.getUChar("state", LAUNCH_PAD);
  telemetryOn = prefs.getBool("cx", false);
  refPressurePa = prefs.getFloat("ref", 101325.0f);
  maxAlt = prefs.getFloat("max", 0);
}

float altitudeFrom(float p) {
  // rumus barometrik standar, relatif ke tekanan landasan
  return 44330.0f * (1.0f - powf(p / refPressurePa, 0.1903f));
}

// tambahkan satu field ke paket; NaN atau pointer kosong -> field kosong
void addF(String &s, float v, int dec) {
  s += ',';
  if (!isnan(v)) s += String(v, dec);
}
void addS(String &s, const char *v) {
  s += ',';
  s += v;
}

void radioWaitReady() {
  // AUX LOW = E32 masih memancar / sibuk; tunggu paling lama 300 ms
  uint32_t t0 = millis();
  while (digitalRead(E32_AUX) == LOW && millis() - t0 < 300) delay(1);
}

void missionTime(char *out) {
  if (!timeSet && gps.time.isValid() && gps.date.isValid() && gps.date.year() > 2020) {
    timeBaseSec = gps.time.hour() * 3600UL + gps.time.minute() * 60UL + gps.time.second();
    timeBaseMs = millis();
    timeSet = true;  // belum ada perintah ST: pakai jam GPS
  }
  uint32_t s = timeSet ? (timeBaseSec + (millis() - timeBaseMs) / 1000) % 86400UL : millis() / 1000;
  sprintf(out, "%02lu:%02lu:%02lu", (unsigned long)(s / 3600), (unsigned long)((s / 60) % 60), (unsigned long)(s % 60));
}

// ---------------- sensor ----------------
bool beginBaro() {
  // BME280 (ada kelembaban) dulu, kalau gagal coba BMP280. Alamat 0x76 lalu 0x77.
  for (uint8_t addr : {0x76, 0x77}) {
    if (bme.begin(addr, &Wire)) { baro = BARO_BME280; return true; }
  }
  for (uint8_t addr : {0x76, 0x77}) {
    if (bmp.begin(addr)) { baro = BARO_BMP280; return true; }
  }
  baro = BARO_NONE;
  return false;
}

void readSensors() {
  if (mpuOk) {
    sensors_event_t a, g, t;
    mpu.getEvent(&a, &g, &t);
    float ra[3] = {a.acceleration.x, a.acceleration.y, a.acceleration.z};
    float rg[3] = {g.gyro.x, g.gyro.y, g.gyro.z};
    for (int i = 0; i < 3; i++) {
      acc[i] = ra[AXIS_SOURCE[i]] * AXIS_SIGN[i];
      gyr[i] = rg[AXIS_SOURCE[i]] * AXIS_SIGN[i] * 57.29578f;  // rad/s -> °/s
    }
  }

  float p = NAN, t = NAN, h = NAN;
  if (baro == BARO_BME280) { t = bme.readTemperature(); p = bme.readPressure(); h = bme.readHumidity(); }
  else if (baro == BARO_BMP280) { t = bmp.readTemperature(); p = bmp.readPressure(); }

  if (baro != BARO_NONE && (isnan(p) || p < 30000 || p > 110000)) {
    // sensor tidak menjawab dengan benar: setelah 10 kali berturut-turut, mulai ulang I2C
    if (++baroFails >= 10) {
      Wire.end();
      Wire.begin(PIN_SDA, PIN_SCL);
      beginBaro();
      baroFails = 0;
      Serial.println("# barometer dimulai ulang");
    }
  } else if (baro != BARO_NONE) {
    baroFails = 0;
    tempC = t;
    humidity = h;
    // filter ringan supaya noise barometer tidak membuat state melompat
    pressurePa = isnan(pressurePa) ? p : pressurePa * 0.7f + p * 0.3f;
  }

  float usedP = (simActive && !isnan(simPressurePa)) ? simPressurePa : pressurePa;
  altitude = isnan(usedP) ? NAN : altitudeFrom(usedP);

#if VBAT_PIN >= 0
  vbat = analogReadMilliVolts(VBAT_PIN) * VBAT_RATIO / 1000.0f;
#endif
}

// ---------------- tahap misi ----------------
void setState(State s) {
  if (s == state) return;
  state = s;
  persist();
  Serial.printf("# STATE -> %s\n", STATE_NAME[s]);
  setCpuFrequencyMhz(s == LAUNCH_PAD ? 80 : 240);  // di landasan cukup 80 MHz (lebih dingin)
}

void updateState(float vspeed) {
  if (isnan(altitude)) return;
  if (altitude > maxAlt) maxAlt = altitude;

  switch (state) {
    case LAUNCH_PAD:
      if (altitude > LAUNCH_ALT) setState(ASCENT);
      break;
    case ASCENT:
      if (altitude < maxAlt - APOGEE_DROP) { setState(APOGEE); apogeeSent = false; }
      break;
    case APOGEE:
      if (apogeeSent) setState(DESCENT);  // pastikan APOGEE muncul di minimal satu paket
      break;
    case DESCENT:
      if (altitude <= RELEASE_ALT) setState(RELEASE);  // TODO: panggil mekanisme release di sini
      break;
    case RELEASE:
      if (altitude < LANDED_ALT && !isnan(vspeed) && fabsf(vspeed) < 1.0f) {
        if (!lowSlowSince) lowSlowSince = millis();
        if (millis() - lowSlowSince > LANDED_SECONDS * 1000UL) setState(LANDED);
      } else {
        lowSlowSince = 0;
      }
      break;
    case LANDED:
      break;
  }
}

// ---------------- manajemen panas ----------------
void updatePowerSave() {
  // hemat hanya selama masih di landasan; setelah meluncur data lebih penting
  bool want = powerSave;
  if (state != LAUNCH_PAD) want = false;
  else if (!isnan(tempC) && tempC > TEMP_WARN) want = true;
  else if (!isnan(tempC) && tempC < TEMP_NORMAL) want = false;
  if (want != powerSave) {
    powerSave = want;
    Serial.printf("# mode hemat %s (suhu %.1f C)\n", powerSave ? "AKTIF" : "mati", tempC);
  }
}

void updateBuzzer() {
  bool on = buzzerManual;
  if (state == LANDED) on = on || (millis() / 1000) % 2 == 0;  // bunyi putus-putus untuk pencarian
  if (powerSave) on = false;
  digitalWrite(BUZZER_PIN, on ? HIGH : LOW);
}

// ---------------- perintah ----------------
void handleCommand(String line) {
  line.trim();
  if (!line.startsWith("CMD,")) return;
  // pecah per koma
  String part[5];
  int n = 0, start = 0;
  for (int i = 0; i <= (int)line.length() && n < 5; i++) {
    if (i == (int)line.length() || line[i] == ',') { part[n++] = line.substring(start, i); start = i + 1; }
  }
  if (n < 3 || part[1] != TEAM_ID) return;  // bukan untuk tim kita
  String cmd = part[2], arg = n > 3 ? part[3] : "", arg2 = n > 4 ? part[4] : "";
  bool ok = true;

  if (cmd == "CX" && (arg == "ON" || arg == "OFF")) {
    telemetryOn = arg == "ON";
  } else if (cmd == "ST") {
    if (arg == "GPS" && gps.time.isValid()) {
      timeBaseSec = gps.time.hour() * 3600UL + gps.time.minute() * 60UL + gps.time.second();
    } else if (arg.length() == 8 && arg[2] == ':' && arg[5] == ':') {
      timeBaseSec = arg.substring(0, 2).toInt() * 3600UL + arg.substring(3, 5).toInt() * 60UL + arg.substring(6, 8).toInt();
    } else ok = false;
    if (ok) { timeBaseMs = millis(); timeSet = true; }
  } else if (cmd == "CAL") {
    if (!isnan(pressurePa)) refPressurePa = pressurePa;
    packetCount = 0;  // aturan AAS: PACKET_COUNT direset saat CanSat dipasang di landasan
    maxAlt = 0;
    state = LAUNCH_PAD;
  } else if (cmd == "SIM" && arg == "ENABLE") {
    simEnabled = true;
  } else if (cmd == "SIM" && arg == "ACTIVATE") {
    ok = simEnabled;  // ACTIVATE hanya berlaku setelah ENABLE
    simActive = ok;
  } else if (cmd == "SIM" && arg == "DISABLE") {
    simEnabled = simActive = false;
    simPressurePa = NAN;
  } else if (cmd == "SIMP") {
    if (simActive) simPressurePa = arg.toFloat(); else ok = false;
  } else if (cmd == "MEC" && arg == "BUZZER" && (arg2 == "ON" || arg2 == "OFF")) {
    buzzerManual = arg2 == "ON";
  } else {
    ok = false;
  }

  if (ok) {
    // CMD_ECHO tanpa koma, mis. CXON, CAL, SIMP101325, MECBUZZERON
    String echo = cmd + arg + arg2;
    echo.toCharArray(cmdEcho, sizeof(cmdEcho));
    persist();
  }
  Serial.printf("# perintah %s: %s\n", ok ? "diterima" : "DITOLAK", line.c_str());
}

void pollLines(Stream &in, String &buf) {
  while (in.available()) {
    char c = in.read();
    if (c == '\r' || c == '\n') {
      if (buf.length()) handleCommand(buf);
      buf = "";
    } else if (buf.length() < 80) {
      buf += c;
    }
  }
}

// ---------------- paket ----------------
String buildPacket() {
  char t[9], gt[9] = "";
  missionTime(t);
  if (gps.time.isValid()) sprintf(gt, "%02d:%02d:%02d", gps.time.hour(), gps.time.minute(), gps.time.second());
  bool fix = gps.location.isValid();

  String s = TEAM_ID;
  addS(s, t);
  s += ','; s += packetCount;
  addS(s, simActive ? "S" : "F");
  addS(s, STATE_NAME[state]);
  addF(s, altitude, 1);
  addF(s, tempC, 1);
  float p = (simActive && !isnan(simPressurePa)) ? simPressurePa : pressurePa;
  addF(s, p / 1000.0f, 1);  // kPa
  addF(s, vbat, 1);
  for (int i = 0; i < 3; i++) addF(s, gyr[i], 1);
  for (int i = 0; i < 3; i++) addF(s, acc[i], 2);
  for (int i = 0; i < 3; i++) addF(s, NAN, 2);  // MAG: MPU6050 tidak punya magnetometer
  addS(s, gt);
  addF(s, gps.altitude.isValid() ? gps.altitude.meters() : NAN, 1);
  addF(s, fix ? gps.location.lat() : NAN, 4);
  addF(s, fix ? gps.location.lng() : NAN, 4);
  s += ','; s += gps.satellites.isValid() ? gps.satellites.value() : 0;
  addS(s, cmdEcho);
  s += ',';                                     // kolom kosong pemisah field tambahan
  addF(s, NAN, 2);                              // CURRENT: belum ada INA219
  addF(s, humidity, 1);
  addF(s, gps.speed.isValid() ? gps.speed.mps() : NAN, 1);
  addF(s, gps.course.isValid() ? gps.course.deg() : NAN, 0);
  return s;
}

void sendTelemetry() {
  packetCount++;
  String pkt = buildPacket();
  radioWaitReady();
  Radio.print(pkt);
  Radio.print('\r');           // aturan AAS: paket diakhiri satu carriage return
  Serial.println(pkt);         // salinan ke USB untuk uji di meja

  if (sdOk) {
    logFile.println(pkt);
    // mode hemat: tulis fisik ke kartu lebih jarang
    if (millis() - lastFlush > (powerSave ? 30000UL : 1000UL)) { logFile.flush(); lastFlush = millis(); }
  }
  if (state == APOGEE) apogeeSent = true;
  prefs.putUInt("count", packetCount);
}

// ---------------- setup & loop ----------------
void setup() {
  Serial.begin(115200);
  setCpuFrequencyMhz(80);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(E32_M0, OUTPUT);
  pinMode(E32_M1, OUTPUT);
  pinMode(E32_AUX, INPUT_PULLUP);
  digitalWrite(E32_M0, LOW);   // mode normal
  digitalWrite(E32_M1, LOW);

  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setTimeOut(20);         // jangan sampai program macet kalau sensor I2C tidak menjawab
  GpsSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
  Radio.begin(E32_BAUD, SERIAL_8N1, E32_RX, E32_TX);

  prefs.begin("cansat", false);
  loadPersisted();
  if (state != LAUNCH_PAD) setCpuFrequencyMhz(240);

  mpuOk = mpu.begin(0x68, &Wire);
  if (mpuOk) {
    mpu.setAccelerometerRange(MPU6050_RANGE_16_G);  // dorongan motor bisa lebih dari 8 g
    mpu.setGyroRange(MPU6050_RANGE_1000_DEG);
    mpu.setFilterBandwidth(MPU6050_BAND_21_HZ);
  }
  beginBaro();

  sdOk = SD.begin(SD_CS);
  if (sdOk) {
    logFile = SD.open("/flight.csv", FILE_APPEND);
    sdOk = (bool)logFile;
  }

  Serial.printf("# CanSat %s siap. MPU6050 %s, barometer %s, SD %s, telemetri %s, state %s, paket %lu\n",
                TEAM_ID, mpuOk ? "OK" : "GAGAL",
                baro == BARO_BME280 ? "BME280" : baro == BARO_BMP280 ? "BMP280 (tanpa kelembaban)" : "GAGAL",
                sdOk ? "OK" : "tidak ada", telemetryOn ? "ON" : "OFF (menunggu CX ON)",
                STATE_NAME[state], (unsigned long)packetCount);
}

void loop() {
  static uint32_t lastSensor = 0, lastTelemetry = 0, lastAltSample = 0;
  uint32_t now = millis();

  while (GpsSerial.available()) gps.encode(GpsSerial.read());
  pollLines(Radio, radioLine);
  pollLines(Serial, usbLine);

  if (now - lastSensor >= SENSOR_MS) {
    lastSensor = now;
    readSensors();
  }

  // kecepatan vertikal dari selisih altitude 1 detik
  float vspeed = NAN;
  if (now - lastAltSample >= 1000) {
    lastAltSample = now;
    altHistory[0] = altHistory[1];
    altHistory[1] = altitude;
  }
  if (!isnan(altHistory[0]) && !isnan(altHistory[1])) vspeed = altHistory[1] - altHistory[0];

  updateState(vspeed);
  updatePowerSave();
  updateBuzzer();

  // siaga: sebelum CX ON radio hanya mendengar, tidak memancar (lebih dingin & hemat baterai)
  if (telemetryOn && now - lastTelemetry >= TELEMETRY_MS) {
    lastTelemetry = now;
    sendTelemetry();
  }
}
