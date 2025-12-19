#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <SoftwareSerial.h>
#include "AD5933.h"

// ---------- ПИНЫ ----------

// I2C: LCD + AD5933
#define SDA_PIN 4   //  SDA лінія I2C (для ESP8266)
#define SCL_PIN 5   //  SCL лінія I2C (для ESP8266)

// HC-05: TXD -> D6, RXD -> D7
#define BT_RX_PIN D6   // RX пін мікроконтролера (сюди приходить TX модуля HC-05)
#define BT_TX_PIN D7   // TX пін мікроконтролера (сюди підключений RX модуля HC-05)

// ---------- AD5933: sweep ----------
const long START_FREQ    = 30000;   // стартова частота 30 кГц
const long FREQ_INCR     = 1000;    // крок 1 кГц
const uint8_t NUM_POINTS = 10;      // 10 точок (від 30 до 39 кГц)
const uint8_t NUM_INCR   = NUM_POINTS - 1;

const uint16_t STATUS_DELAY_MS  = 10;   // пауза між перевірками статусу
const uint16_t STEP_TIMEOUT_MS  = 2000; // максимум 2 секунди на одну частоту

// ---------- ОБ'ЄКТИ ----------
LiquidCrystal_I2C lcd(0x27, 16, 2);  // LCD
SoftwareSerial BTSerial(BT_RX_PIN, BT_TX_PIN);  // софт-UART для Bluetooth (RX, TX)

String bt_cmd; // буфер для  команди
bool cmdReady = false;

// ---------- sweep по 10 частотам ----------
bool ad5933Sweep10(int *realArr, int *imagArr) { // перевести AD5933 у standby (стабільний стан перед запуском)
  if (!AD5933::setPowerMode(POWER_STANDBY)) {
    Serial.println("setPowerMode(STANDBY) failed");
    return false;
  }

  if (!AD5933::setControlMode(CTRL_INIT_START_FREQ)) { // Ініціалізація стартової частоти
    Serial.println("CTRL_INIT_START_FREQ failed");
    return false;
  }

  if (!AD5933::setControlMode(CTRL_START_FREQ_SWEEP)) { // Запуск sweep-режиму
    Serial.println("CTRL_START_FREQ_SWEEP failed");
    return false;
  }

  for (uint8_t i = 0; i < NUM_POINTS; i++) { // Цикл по 10 частотах
    unsigned long t0 = millis(); // таймер для захисту від зависання
    bool ready = false;
    byte status = 0;

    while (millis() - t0 < STEP_TIMEOUT_MS) { // чекаємо, поки AD5933 скаже "дані готові"
      status = AD5933::readStatusRegister();  // читаємо STATUS регістр

      if (status & STATUS_DATA_VALID) { // якщо біт DATA_VALID піднятий — можна читати real/imag
        ready = true;
        break;
      }
      delay(STATUS_DELAY_MS);
    }

    if (!ready) {
      Serial.print("Timeout waiting DATA_VALID at step ");
      Serial.println(i);
      return false;
    }

    if (!AD5933::getComplexData(&realArr[i], &imagArr[i])) {//  комплексні дані real та imag
      Serial.print("getComplexData failed at step ");
      Serial.println(i);
      return false;
    }

    if (i < NUM_POINTS - 1) { // якщо це не остання точка збільшення частоти на FREQ_INCR
      if (!AD5933::setControlMode(CTRL_INCREMENT_FREQ)) {
        Serial.println("CTRL_INCREMENT_FREQ failed");
        return false;
      }
    }
  }

  AD5933::setPowerMode(POWER_STANDBY); // після sweep назад у standby
  return true;
}

// ---------- SETUP ----------
void setup() {
  Serial.begin(9600);     // USB-лог
  BTSerial.begin(9600);   // Bluetooth HC-05
  delay(300);

  Wire.begin(SDA_PIN, SCL_PIN);

 // ініціалізація LCD
  lcd.init();
  lcd.backlight();
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("AD5933 BT API");
  lcd.setCursor(0, 1);
  lcd.print("Init...");

  bool ok = true;  // прапорець успішної ініціалізації AD5933

  if (!AD5933::reset()) ok = false;  // скидання AD5933
  if (!AD5933::setInternalClock(true)) ok = false; // внутрішній генератор такту
  if (!AD5933::setStartFrequency(START_FREQ)) ok = false; // стартова частота
  if (!AD5933::setIncrementFrequency(FREQ_INCR)) ok = false; // крок
  if (!AD5933::setNumberIncrements(NUM_INCR)) ok = false; // кількість інкрементів
  if (!AD5933::setPGAGain(PGA_GAIN_X1)) ok = false;  // підсилення PGA = 1

  if (!ok) {
    Serial.println("AD5933 init ERROR");
    lcd.clear();
    lcd.setCursor(0, 0);
    lcd.print("AD5933 ERR");
    while (true) delay(1000);
  }

  Serial.println("AD5933 init OK");
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("AD5933 BT API");
  lcd.setCursor(0, 1);
  lcd.print("Waiting cmd...");
}

// ---------- LOOP ----------
void loop() {
  // --- прийом команди по Bluetooth ---
  while (BTSerial.available()) {
    char c = BTSerial.read();

     // debug у USB-лог
    Serial.print("DBG_RX: ");
    Serial.println((int)c);
     // якщо зустріли \n — команда завершена
    if (c == '\n') {
      cmdReady = true;
      break;
    } else if (c != '\r') {
      bt_cmd += c;
    }
  }

  if (cmdReady) {  // якщо команда готова
    bt_cmd.trim();
    Serial.print("DBG_CMD: ");
    Serial.println(bt_cmd);

    // Flask шукає пристрій по портах і шле PING_SYN
    // якщо відповідь PONG_ACK — значить "це наш девайс"
    if (bt_cmd == "PING_SYN") {
      BTSerial.println("PONG_ACK");              // відповідь для автопошуку
      Serial.println("DBG: PING_SYN -> PONG_ACK");
    // показ на LCD що handshake відбувся
      lcd.clear();
      lcd.setCursor(0,0);
      lcd.print("BT Handshake");
      lcd.setCursor(0,1);
      lcd.print("PONG_ACK sent");
      delay(200);

    } else if (bt_cmd == "MEASURE") { // команда вимірювання
      lcd.clear();
      lcd.setCursor(0, 0);
      lcd.print("BT cmd: MEASURE");
      lcd.setCursor(0, 1);
      lcd.print("Starting...");
      handleMeasure(); // запуск sweep і відправка JSON

    } else {
      Serial.println("Unknown cmd"); // якщо команда невідома
      BTSerial.println("{\"error\":\"unknown_cmd\"}");

      lcd.clear();
      lcd.setCursor(0, 0);
      lcd.print("Unknown cmd");
      delay(700);
    }

    bt_cmd = ""; // скидання буферу команди
    cmdReady = false;

    lcd.clear(); // повернення екрану у режим очікування
    lcd.setCursor(0, 0);
    lcd.print("AD5933 BT API");
    lcd.setCursor(0, 1);
    lcd.print("Waiting cmd...");
  }
}

// ---------- ОБРОБНИК MEASURE ----------
void handleMeasure() {
  int realVals[NUM_POINTS]; // масив real для 10 точок
  int imagVals[NUM_POINTS]; // масив imag для 10 точок

  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Measuring...");
  lcd.setCursor(0, 1);
  lcd.print("Sweep 10 pts");

  Serial.println("DBG: start sweep");

  bool ok = ad5933Sweep10(realVals, imagVals); // запуск sweep

  if (!ok) { // якщо sweep не вдався
    lcd.clear();
    lcd.setCursor(0, 0);
    lcd.print("Sweep FAIL");

    Serial.println("DBG: sweep failed");
    BTSerial.println("{\"error\":\"measure_failed\"}");
    return;
  }

  lcd.clear(); // остання частота і її real  на LCD
  lcd.setCursor(0, 0);
  lcd.print("Last f:");
  lcd.print(START_FREQ + (NUM_POINTS - 1) * FREQ_INCR);
  lcd.setCursor(0, 1);
  lcd.print("Re:");
  lcd.print(realVals[NUM_POINTS - 1]);

  Serial.println("DBG: sending JSON sweep");
  // формування JSON у форматі:
  // {"points":[{"f":30000,"real":...,"imag":...}, ... ]}
  BTSerial.print("{\"points\":[");
  for (uint8_t i = 0; i < NUM_POINTS; i++) {
    if (i > 0) BTSerial.print(",");
    long freq = START_FREQ + (long)i * FREQ_INCR;
    BTSerial.print("{\"f\":");
    BTSerial.print(freq);
    BTSerial.print(",\"real\":");
    BTSerial.print(realVals[i]);
    BTSerial.print(",\"imag\":");
    BTSerial.print(imagVals[i]);
    BTSerial.print("}");
  }
  BTSerial.println("]}");

  Serial.println("DBG: JSON sweep sent");
}
