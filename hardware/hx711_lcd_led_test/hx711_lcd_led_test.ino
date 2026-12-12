#include <LabMateHx711.h>
#include <Wire.h>
#include <hd44780.h>
#include <hd44780ioClass/hd44780_I2Cexp.h>

using namespace labmate_hx711;

const uint8_t RED_PIN = 3;
const uint8_t YELLOW_PIN = 11;
const uint8_t GREEN_PIN = 6;
const uint8_t LCD_COLS = 16;
const uint8_t LCD_ROWS = 2;

WeightSession weight;
hd44780_I2Cexp lcd;
bool lcdReady = false;

void finishLcdLine(size_t written) {
  for (; written < LCD_COLS; ++written) {
    lcd.write(' ');
  }
}

void writeLcdLine(uint8_t row, const __FlashStringHelper* text) {
  if (lcdReady && lcd.setCursor(0, row) == 0) {
    finishLcdLine(lcd.print(text));
  }
}

void displayWeight(float grams) {
  if (lcdReady && lcd.setCursor(0, 0) == 0) {
    const size_t numberLength = lcd.print(grams, 2);
    finishLcdLine(numberLength + lcd.print(F(" g")));
  }
}

void showSensorFault() {
  weight.invalidateTare();
  writeLcdLine(0, F("HX711 ERROR"));
}

void setLed(uint8_t pin, const __FlashStringHelper* label) {
  digitalWrite(RED_PIN, LOW);
  digitalWrite(YELLOW_PIN, LOW);
  digitalWrite(GREEN_PIN, LOW);
  if (pin != 0) {
    digitalWrite(pin, HIGH);
  }
  writeLcdLine(1, label);
  Serial.print(F("OK LED "));
  Serial.println(label);
}

void printI2cLevels() {
  Serial.print(F("I2C_LINES SDA="));
  Serial.print(digitalRead(SDA));
  Serial.print(F(" SCL="));
  Serial.println(digitalRead(SCL));
}

void printStatus() {
  Serial.print(F("LED_PINS R="));
  Serial.print(digitalRead(RED_PIN));
  Serial.print(F(" Y="));
  Serial.print(digitalRead(YELLOW_PIN));
  Serial.print(F(" G="));
  Serial.println(digitalRead(GREEN_PIN));

  if (!lcdReady) {
    Serial.println(F("ERR LCD_UNAVAILABLE"));
    printI2cLevels();
    return;
  }
  for (uint8_t row = 0; row < LCD_ROWS; ++row) {
    if (lcd.setCursor(0, row) != 0) {
      Serial.println(F("ERR LCD_READBACK"));
      return;
    }
    char text[LCD_COLS + 1];
    for (uint8_t column = 0; column < LCD_COLS; ++column) {
      const int value = lcd.read();
      if (value < 0) {
        Serial.println(F("ERR LCD_READBACK"));
        return;
      }
      text[column] = static_cast<char>(value);
    }
    text[LCD_COLS] = '\0';
    Serial.print(F("LCD_LINE "));
    Serial.print(row + 1);
    Serial.print(' ');
    Serial.println(text);
  }
}

void handleCommand(char* line) {
  char* rest;
  const char* command = strtok_r(line, " \t", &rest);
  if (command == nullptr) {
    return;
  }
  if (weight.handleCommand(command, rest)) {
    if (weight.sensorTimedOut()) {
      showSensorFault();
    }
    return;
  }
  if (strtok_r(nullptr, " \t", &rest) != nullptr) {
    Serial.println(F("ERR UNKNOWN_COMMAND"));
  } else if (strcmp(command, "red") == 0) {
    setLed(RED_PIN, F("RED"));
  } else if (strcmp(command, "yellow") == 0) {
    setLed(YELLOW_PIN, F("YELLOW"));
  } else if (strcmp(command, "green") == 0) {
    setLed(GREEN_PIN, F("GREEN"));
  } else if (strcmp(command, "off") == 0) {
    setLed(0, F("OFF"));
  } else if (strcmp(command, "status") == 0) {
    printStatus();
  } else {
    Serial.println(F("ERR UNKNOWN_COMMAND"));
  }
}

void setupLcd() {
  Wire.begin();
  Wire.setWireTimeout(25000, true);
  if (digitalRead(SDA) == LOW || digitalRead(SCL) == LOW) {
    Serial.println(F("ERR LCD_BUS_LOW"));
    printI2cLevels();
    return;
  }
  bool foundDevice = false;
  for (uint8_t address = 0x08; address <= 0x77; ++address) {
    Wire.beginTransmission(address);
    const uint8_t result = Wire.endTransmission();
    if (Wire.getWireTimeoutFlag()) {
      Serial.println(F("ERR LCD_I2C_TIMEOUT"));
      printI2cLevels();
      return;
    }
    if (result == 0) {
      foundDevice = true;
      Serial.print(F("I2C_FOUND 0x"));
      if (address < 0x10) {
        Serial.print('0');
      }
      Serial.println(address, HEX);
    }
  }
  if (!foundDevice) {
    Serial.println(F("ERR LCD_NOT_FOUND"));
    return;
  }

  const int result = lcd.begin(LCD_COLS, LCD_ROWS);
  if (result != 0) {
    Serial.print(F("ERR LCD_INIT "));
    Serial.println(result);
    return;
  }
  lcdReady = true;
  Serial.print(F("LCD_ADDR 0x"));
  Serial.println(lcd.getProp(hd44780_I2Cexp::Prop_addr), HEX);
  writeLcdLine(0, F("TARE REQUIRED"));
  writeLcdLine(1, F("OFF"));
}

void setup() {
  Serial.begin(BAUD_RATE);
  pinMode(RED_PIN, OUTPUT);
  pinMode(YELLOW_PIN, OUTPUT);
  pinMode(GREEN_PIN, OUTPUT);
  digitalWrite(RED_PIN, LOW);
  digitalWrite(YELLOW_PIN, LOW);
  digitalWrite(GREEN_PIN, LOW);
  weight.begin();
  // A disconnected DOUT stays high, so the HX711 readiness wait times out.
  pinMode(HX711_DOUT_PIN, INPUT_PULLUP);
  Serial.println(F("READY"));
  setupLcd();
}

void loop() {
  readCommands(handleCommand);

  static unsigned long lastReadMs = 0;
  if (millis() - lastReadMs >= READ_INTERVAL_MS) {
    long sample;
    if (weight.readRaw(sample)) {
      weight.printReading(sample);
      if (weight.hasWeight()) {
        displayWeight(weight.grams(sample));
      } else {
        writeLcdLine(0, F("TARE REQUIRED"));
      }
    } else {
      showSensorFault();
    }
    lastReadMs = millis();
  }
}
