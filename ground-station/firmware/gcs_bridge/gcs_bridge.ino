// =====================================================================
// Jembatan ground station: EBYTE E32 <-> USB laptop (ESP32 DevKit)
//
// - Paket dari CanSat (radio) diteruskan ke USB, satu paket per baris.
// - Baris dari laptop (perintah CMD,...) dikirim ke CanSat lewat radio.
// - Baris yang diawali "#" adalah catatan dari jembatan, bukan paket.
// Di aplikasi ground station pilih: Radio lewat port serial, Radio = "Teks mentah per baris", Baud 115200.
//
// Kabel E32 sama dengan di CanSat: TXD->26, RXD<-27, M0->32, M1->33, AUX->25, VCC 3.3–5 V, GND.
// Pengaturan radio (frekuensi/channel, air data rate, alamat) harus SAMA dengan modul di CanSat.
// =====================================================================

#define E32_RX 26
#define E32_TX 27
#define E32_M0 32
#define E32_M1 33
#define E32_AUX 25
#define E32_BAUD 9600

HardwareSerial Radio(1);
String fromRadio, fromUsb;

void radioWaitReady() {
  uint32_t t0 = millis();
  while (digitalRead(E32_AUX) == LOW && millis() - t0 < 300) delay(1);
}

void setup() {
  Serial.begin(115200);
  pinMode(E32_M0, OUTPUT);
  pinMode(E32_M1, OUTPUT);
  pinMode(E32_AUX, INPUT_PULLUP);
  digitalWrite(E32_M0, LOW);  // mode normal (transparan)
  digitalWrite(E32_M1, LOW);
  Radio.begin(E32_BAUD, SERIAL_8N1, E32_RX, E32_TX);
  Serial.println("# jembatan GCS siap");
}

void loop() {
  // radio -> USB. Paket CanSat diakhiri CR; E32 bisa memecah paket panjang, jadi tunggu sampai CR/LF.
  while (Radio.available()) {
    char c = Radio.read();
    if (c == '\r' || c == '\n') {
      if (fromRadio.length()) Serial.println(fromRadio);
      fromRadio = "";
    } else if (fromRadio.length() < 300) {
      fromRadio += c;
    }
  }

  // USB -> radio (perintah dari laptop)
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r' || c == '\n') {
      if (fromUsb.startsWith("CMD,")) {
        radioWaitReady();
        Radio.print(fromUsb);
        Radio.print('\r');
        Serial.print("# terkirim ke CanSat: ");
        Serial.println(fromUsb);
      }
      fromUsb = "";
    } else if (fromUsb.length() < 80) {
      fromUsb += c;
    }
  }
}
