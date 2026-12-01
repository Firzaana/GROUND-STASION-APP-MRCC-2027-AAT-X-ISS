
#include <Wire.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_BMP280.h>
#include <TinyGPSPlus.h>

// ==============================
// SENSOR OBJECT
// ==============================

Adafruit_MPU6050 mpu;
Adafruit_BMP280 bmp;
TinyGPSPlus gps;

HardwareSerial GPS_Serial(2);

// ==============================
// CONFIGURATION
// ==============================

#define SDA_PIN 21
#define SCL_PIN 22

#define GPS_RX 16
#define GPS_TX 17

#define MPU_ADDRESS 0x68

bool bmpFound = false;
bool mpuFound = false;

// ==============================
// SETUP
// ==============================

void setup() {
  Serial.begin(115200);

  Wire.begin(SDA_PIN, SCL_PIN);

  GPS_Serial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);

  delay(1000);

  Serial.println("CANSAT_READY");

  // MPU6050
  mpuFound = mpu.begin(MPU_ADDRESS, &Wire);

  if (mpuFound) {
    mpu.setAccelerometerRange(MPU6050_RANGE_8_G);
    mpu.setGyroRange(MPU6050_RANGE_500_DEG);
    mpu.setFilterBandwidth(MPU6050_BAND_21_HZ);
  }

  // BMP280
  bmpFound = bmp.begin(0x76);

  if (!bmpFound) {
    bmpFound = bmp.begin(0x77);
  }
}

// ==============================
// LOOP
// ==============================

void loop() {

  // Read GPS continuously
  while (GPS_Serial.available()) {
    gps.encode(GPS_Serial.read());
  }

  // Read MPU6050
  float ax = 0, ay = 0, az = 0;
  float gx = 0, gy = 0, gz = 0;
  float mpuTemp = 0;

  if (mpuFound) {
    sensors_event_t accel, gyro, temp;

    mpu.getEvent(&accel, &gyro, &temp);

    ax = accel.acceleration.x;
    ay = accel.acceleration.y;
    az = accel.acceleration.z;

    gx = gyro.gyro.x;
    gy = gyro.gyro.y;
    gz = gyro.gyro.z;

    mpuTemp = temp.temperature;
  }

  // Read BMP280
  float bmpTemp = 0;
  float pressure = 0;
  float altitude = 0;

  if (bmpFound) {
    bmpTemp = bmp.readTemperature();
    pressure = bmp.readPressure() / 100.0;
    altitude = bmp.readAltitude(1013.25);
  }

  // GPS data
  double latitude = 0;
  double longitude = 0;
  double gpsAltitude = 0;
  double speed = 0;

  int satellites = 0;
  bool gpsValid = gps.location.isValid();

  if (gpsValid) {
    latitude = gps.location.lat();
    longitude = gps.location.lng();
  }

  if (gps.altitude.isValid()) {
    gpsAltitude = gps.altitude.meters();
  }

  if (gps.speed.isValid()) {
    speed = gps.speed.kmph();
  }

  if (gps.satellites.isValid()) {
    satellites = gps.satellites.value();
  }

  // ==============================
  // CSV TELEMETRY
  // ==============================

  Serial.printf(
    "%lu,%.3f,%.3f,%.3f,"
    "%.3f,%.3f,%.3f,"
    "%.2f,%.2f,%.2f,%.2f,"
    "%.7f,%.7f,%.2f,%.2f,%d,%d,%d,%d\n",

    millis(),

    ax, ay, az,
    gx, gy, gz,

    mpuTemp,
    bmpTemp,
    pressure,
    altitude,

    latitude,
    longitude,
    gpsAltitude,
    speed,
    satellites,

    gpsValid ? 1 : 0,
    mpuFound ? 1 : 0,
    bmpFound ? 1 : 0
  );

  delay(50);
}
