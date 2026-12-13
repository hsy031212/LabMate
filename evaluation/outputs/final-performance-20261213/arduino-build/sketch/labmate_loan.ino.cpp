#include <Arduino.h>
#line 1 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
#include "LabMateHx711.h"
#include <Servo.h>
#include <Wire.h>
#include <hd44780.h>
#include <hd44780ioClass/hd44780_I2Cexp.h>
#include <new>

using namespace labmate_hx711;

const uint8_t RED_PIN = 6;
const uint8_t GREEN_PIN = 7;
const uint8_t SERVO_PIN = 9;
const uint8_t DOOR_CLOSED = 0;
const uint8_t DOOR_OPEN = 90;
const uint8_t LCD_COLS = 16;
const uint8_t LCD_ROWS = 2;
const uint8_t MAX_PAGES = 24;
const unsigned long PAGE_INTERVAL_MS = 1800;

WeightSession weight;
Servo doorServo;
hd44780_I2Cexp lcd;
bool lcdReady = false;
char pages[MAX_PAGES][LCD_COLS + 1];
uint8_t pageCount = 0;
uint8_t currentPage = 0;
unsigned long lastPageMs = 0;
bool showingResult = false;

#line 30 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
bool i2cResponds(uint8_t address);
#line 35 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
uint8_t findLcdAddress();
#line 51 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
bool ensureLcd();
#line 82 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
bool writeLine(uint8_t row, const char* text);
#line 98 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
bool validLine(const char* text);
#line 111 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
void setLeds(bool green, bool red);
#line 122 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
void clearPages();
#line 128 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
void clearResult();
#line 135 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
bool showLcd(const char* title);
#line 150 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
bool validLedState(const char* token);
#line 154 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
void handleLedCommand(char* rest);
#line 166 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
void handleServoCommand(const char* angleText);
#line 181 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
void reportI2c();
#line 206 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
void handleCommand(char* line);
#line 254 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
void setup();
#line 269 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
void loop();
#line 30 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/labmate_loan.ino"
bool i2cResponds(uint8_t address) {
  Wire.beginTransmission(address);
  return Wire.endTransmission() == 0;
}

uint8_t findLcdAddress() {
  // PCF8574/MCP23008 and PCF8574A address ranges used by hd44780_I2Cexp.
  const uint8_t firstAddresses[] = {0x20, 0x38};
  for (uint8_t first : firstAddresses) {
    for (uint8_t address = first; address < first + 8; ++address) {
      if (i2cResponds(address)) {
        return address;
      }
      if (Wire.getWireTimeoutFlag()) {
        return 0;
      }
    }
  }
  return 0;
}

bool ensureLcd() {
  if (digitalRead(SDA) == LOW || digitalRead(SCL) == LOW) {
    lcdReady = false;
    Serial.println(F("ERR LCD_BUS_LOW"));
    return false;
  }

  Wire.clearWireTimeoutFlag();
  if (lcdReady && i2cResponds(lcd.getProp(hd44780_I2Cexp::Prop_addr))) {
    return true;
  }
  lcdReady = false;
  const uint8_t address = Wire.getWireTimeoutFlag() ? 0 : findLcdAddress();
  if (address != 0) {
    // Reuse the same storage and give the library an address on each initialization attempt.
    new (&lcd) hd44780_I2Cexp(address);
    lcdReady = lcd.begin(LCD_COLS, LCD_ROWS) == 0 && !Wire.getWireTimeoutFlag();
  }
  if (Wire.getWireTimeoutFlag()) {
    Serial.println(F("ERR LCD_I2C_TIMEOUT"));
  } else if (address == 0) {
    Serial.println(F("ERR LCD_NOT_FOUND"));
  } else if (!lcdReady) {
    Serial.println(F("ERR LCD_INIT"));
  } else {
    Serial.print(F("LCD_ADDR 0x"));
    Serial.println(address, HEX);
  }
  return lcdReady;
}

bool writeLine(uint8_t row, const char* text) {
  const char* displayText = text;
  lcdReady = lcdReady && lcd.setCursor(0, row) == 0;
  for (uint8_t column = 0; column < LCD_COLS && lcdReady; ++column) {
    const uint8_t character = *text == '\0' ? ' ' : static_cast<uint8_t>(*text++);
    lcdReady = lcd.write(character) == 1;
  }
  if (lcdReady) {
    Serial.print(F("LCD_LINE "));
    Serial.print(row + 1);
    Serial.print(' ');
    Serial.println(displayText);
  }
  return lcdReady;
}

bool validLine(const char* text) {
  const size_t length = strlen(text);
  if (length == 0 || length > LCD_COLS) {
    return false;
  }
  for (size_t i = 0; i < length; ++i) {
    if (text[i] < ' ' || text[i] > '~') {
      return false;
    }
  }
  return true;
}

void setLeds(bool green, bool red) {
  digitalWrite(RED_PIN, LOW);
  digitalWrite(GREEN_PIN, LOW);
  if (green) {
    digitalWrite(GREEN_PIN, HIGH);
  }
  if (red) {
    digitalWrite(RED_PIN, HIGH);
  }
}

void clearPages() {
  pageCount = 0;
  currentPage = 0;
  showingResult = false;
}

void clearResult() {
  setLeds(false, false);
  clearPages();
  writeLine(0, "LabMate");
  writeLine(1, "");
}

bool showLcd(const char* title) {
  showingResult = false;
  if (!ensureLcd()) {
    return false;
  }
  if (!writeLine(0, title) || !writeLine(1, pageCount > 0 ? pages[0] : "")) {
    Serial.println(F("ERR LCD_WRITE"));
    return false;
  }
  showingResult = true;
  currentPage = 0;
  lastPageMs = millis();
  return true;
}

bool validLedState(const char* token) {
  return token != nullptr && (strcmp(token, "0") == 0 || strcmp(token, "1") == 0);
}

void handleLedCommand(char* rest) {
  char* next = nullptr;
  const char* green = strtok_r(rest, " ", &next);
  const char* red = green == nullptr ? nullptr : strtok_r(nullptr, " ", &next);
  if (!validLedState(green) || !validLedState(red) || strtok_r(nullptr, " ", &next) != nullptr) {
    Serial.println(F("ERR INVALID_LED"));
    return;
  }
  setLeds(green[0] == '1', red[0] == '1');
  Serial.println(F("OK LED"));
}

void handleServoCommand(const char* angleText) {
  uint8_t angle;
  if (strcmp(angleText, "0") == 0) {
    angle = DOOR_CLOSED;
  } else if (strcmp(angleText, "90") == 0) {
    angle = DOOR_OPEN;
  } else {
    Serial.println(F("ERR INVALID_SERVO_ANGLE"));
    return;
  }
  doorServo.write(angle);
  Serial.print(F("OK SERVO "));
  Serial.println(angle);
}

void reportI2c() {
  const int sda = digitalRead(SDA);
  const int scl = digitalRead(SCL);
  Serial.print(F("I2C_LINES SDA="));
  Serial.print(sda);
  Serial.print(F(" SCL="));
  Serial.println(scl);
  if (sda == HIGH && scl == HIGH) {
    Wire.clearWireTimeoutFlag();
    for (uint8_t address = 0x08; address <= 0x77; ++address) {
      const bool found = i2cResponds(address);
      if (Wire.getWireTimeoutFlag()) {
        Serial.println(F("I2C_TIMEOUT"));
        Wire.clearWireTimeoutFlag();
        break;
      }
      if (found) {
        Serial.print(F("I2C_ADDR 0x"));
        Serial.println(address, HEX);
      }
    }
  }
  Serial.println(F("OK I2C"));
}

void handleCommand(char* line) {
  char* rest = nullptr;
  const char* command = strtok_r(line, " ", &rest);
  if (command == nullptr) {
    return;
  }
  if (rest == nullptr) {
    rest = line + strlen(line);
  }
  while (*rest == ' ') {
    ++rest;
  }
  if (weight.handleCommand(command, rest)) {
    return;
  }
  if (strcmp(command, "clear") == 0 && *rest == '\0') {
    clearResult();
    Serial.println(F("OK CLEAR"));
  } else if (strcmp(command, "led") == 0) {
    handleLedCommand(rest);
  } else if (strcmp(command, "servo") == 0) {
    handleServoCommand(rest);
  } else if (strcmp(command, "i2c") == 0 && *rest == '\0') {
    reportI2c();
  } else if (strcmp(command, "lcd_clear") == 0 && *rest == '\0') {
    clearPages();
    if (ensureLcd()) {
      Serial.println(F("OK LCD CLEAR"));
    }
  } else if (strcmp(command, "status") == 0 && *rest == '\0') {
    Serial.print(F("LED_PINS R="));
    Serial.print(digitalRead(RED_PIN));
    Serial.print(F(" G="));
    Serial.print(digitalRead(GREEN_PIN));
    Serial.print(F(" LCD="));
    Serial.println(lcdReady ? 1 : 0);
  } else if (strcmp(command, "page") == 0 && validLine(rest) && pageCount < MAX_PAGES) {
    strcpy(pages[pageCount++], rest);
    Serial.println(F("OK PAGE"));
  } else if (strcmp(command, "lcd") == 0 && validLine(rest)) {
    if (showLcd(rest)) {
      Serial.println(F("OK LCD DISPLAY"));
    }
  } else {
    Serial.println(F("ERR INVALID_COMMAND"));
  }
}

void setup() {
  Serial.begin(BAUD_RATE);
  pinMode(RED_PIN, OUTPUT);
  pinMode(GREEN_PIN, OUTPUT);
  doorServo.write(DOOR_CLOSED);
  doorServo.attach(SERVO_PIN);
  weight.begin();
  pinMode(HX711_DOUT_PIN, INPUT_PULLUP);
  Wire.begin();
  Wire.setWireTimeout(25000, true);
  ensureLcd();
  clearResult();
  Serial.println(F("READY"));
}

void loop() {
  readCommands(handleCommand);
  if (showingResult && pageCount > 1 && millis() - lastPageMs >= PAGE_INTERVAL_MS) {
    currentPage = (currentPage + 1) % pageCount;
    showingResult = writeLine(1, pages[currentPage]);
    lastPageMs = millis();
  }

  static unsigned long lastReadMs = 0;
  if (millis() - lastReadMs >= READ_INTERVAL_MS) {
    long sample;
    if (weight.readRaw(sample)) {
      weight.printReading(sample);
    } else {
      weight.invalidateTare();
    }
    lastReadMs = millis();
  }
}

