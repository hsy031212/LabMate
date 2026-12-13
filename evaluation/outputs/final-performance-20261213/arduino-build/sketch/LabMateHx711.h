#line 1 "/home/hansungai/LabMate-final-validation/hardware/labmate_loan/LabMateHx711.h"
#pragma once

#include <Arduino.h>
#include <HX711.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

namespace labmate_hx711 {

const unsigned long BAUD_RATE = 115200;
const uint8_t HX711_DOUT_PIN = 4;
const uint8_t HX711_SCK_PIN = 5;
const unsigned long READ_INTERVAL_MS = 500;
const unsigned long READY_TIMEOUT_MS = 1000;
const uint8_t SAMPLES_PER_AVERAGE = 10;
const float DEFAULT_COUNTS_PER_GRAM = -940.0f;

class WeightSession {
 public:
  void begin() {
    hx.begin(HX711_DOUT_PIN, HX711_SCK_PIN);
  }

  bool readRaw(long& sample) {
    timedOut = !hx.wait_ready_timeout(READY_TIMEOUT_MS, 1);
    if (timedOut) {
      Serial.println(F("ERR HX711_TIMEOUT"));
      return false;
    }
    sample = hx.read();
    return true;
  }

  bool hasWeight() const {
    return hasTare && countsPerGram != 0.0f;
  }

  bool sensorTimedOut() const {
    return timedOut;
  }

  void invalidateTare() {
    hasTare = false;
  }

  float grams(long sample) const {
    const long deltaSum = sample * SAMPLES_PER_AVERAGE - tareSampleSum;
    const float delta = deltaSum / static_cast<float>(SAMPLES_PER_AVERAGE);
    return delta / countsPerGram;
  }

  void printReading(long sample) const {
    if (hasWeight()) {
      Serial.print(F("WEIGHT_G "));
      Serial.print(grams(sample), 2);
      Serial.print(' ');
    }
    Serial.print(F("RAW "));
    Serial.println(sample);
  }

  bool handleCommand(const char* command, char* rest) {
    if (strcmp(command, "tare") == 0) {
      if (strtok_r(nullptr, " \t", &rest) != nullptr) {
        return false;
      }
      long sum;
      if (collectSampleSum(sum)) {
        tareSampleSum = sum;
        hasTare = true;
        Serial.println(F("OK TARE"));
      }
      return true;
    }
    if (strcmp(command, "cal") == 0) {
      const char* argument = strtok_r(nullptr, " \t", &rest);
      if (argument == nullptr || strtok_r(nullptr, " \t", &rest) != nullptr) {
        Serial.println(F("ERR INVALID_MASS"));
      } else {
        calibrate(argument);
      }
      return true;
    }
    return false;
  }

 private:
  HX711 hx;
  bool timedOut = false;
  bool hasTare = false;
  // Keep the sum so the average retains fractional counts on the Uno.
  long tareSampleSum = 0;
  float countsPerGram = DEFAULT_COUNTS_PER_GRAM;

  bool collectSampleSum(long& sum) {
    long sample;
    // The pending conversion may reflect the load before the command arrived.
    if (!readRaw(sample)) {
      return false;
    }
    sum = 0;
    for (uint8_t index = 0; index < SAMPLES_PER_AVERAGE; ++index) {
      if (!readRaw(sample)) {
        return false;
      }
      sum += sample;
    }
    return true;
  }

  void calibrate(const char* massText) {
    char* end;
    const float mass = strtod(massText, &end);
    if (end == massText || *end != '\0' || !isfinite(mass) || mass <= 0.0f) {
      Serial.println(F("ERR INVALID_MASS"));
      return;
    }
    if (!hasTare) {
      Serial.println(F("ERR TARE_REQUIRED"));
      return;
    }

    long loadedSampleSum;
    if (!collectSampleSum(loadedSampleSum)) {
      return;
    }
    const long deltaSum = loadedSampleSum - tareSampleSum;
    if (deltaSum == 0) {
      Serial.println(F("ERR NO_LOAD_CHANGE"));
      return;
    }

    const float delta = deltaSum / static_cast<float>(SAMPLES_PER_AVERAGE);
    const float scale = delta / mass;
    if (!isfinite(scale) || scale == 0.0f) {
      Serial.println(F("ERR INVALID_SCALE"));
      return;
    }
    countsPerGram = scale;
    Serial.println(F("OK CAL"));
  }
};

inline void readCommands(void (*handleCommand)(char*)) {
  static char line[48];
  static uint8_t length = 0;
  static bool tooLong = false;

  while (Serial.available() > 0) {
    const char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (tooLong) {
        Serial.println(F("ERR COMMAND_TOO_LONG"));
      } else if (length > 0) {
        line[length] = '\0';
        handleCommand(line);
      }
      length = 0;
      tooLong = false;
    } else if (length < sizeof(line) - 1) {
      line[length++] = ch;
    } else {
      tooLong = true;
    }
  }
}

}  // namespace labmate_hx711
