#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* DEVICE_SERIAL = "DEL-AV-001";
const char* DEVICE_KEY = DEVICE_API_KEY;
const char* BACKEND_URL = "http://" BACKEND_HOST ":" "8000";

unsigned long lastReadingMs = 0;

struct SensorData {
  float pm25;
  float pm10;
  float temperature;
  float humidity;
};

bool readConfiguredSensors(SensorData& data) {
  // Hardware adapter required: replace with validated driver for the selected PM, temperature and humidity sensors.
  // Do not return synthetic values in firmware deployed outside simulation mode.
  return false;
}

bool postJson(const char* path, JsonDocument& payload) {
  if (WiFi.status() != WL_CONNECTED) return false;
  HTTPClient http;
  http.begin(String(BACKEND_URL) + path);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_KEY);
  http.setTimeout(5000);
  String body;
  serializeJson(payload, body);
  int code = http.POST(body);
  http.end();
  return code >= 200 && code < 300;
}

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    delay(250);
    static unsigned long lastReconnectMs = 0;
    if (millis() - lastReconnectMs > 10000) {
      WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
      lastReconnectMs = millis();
    }
    return;
  }

  if (millis() - lastReadingMs >= 30000) {
    SensorData data;
    if (readConfiguredSensors(data)) {
      StaticJsonDocument<256> payload;
      payload["serial_number"] = DEVICE_SERIAL;
      payload["pm25"] = data.pm25;
      payload["pm10"] = data.pm10;
      payload["temperature"] = data.temperature;
      payload["humidity"] = data.humidity;
      payload["source"] = "hardware";
      if (!postJson("/api/readings", payload)) {
        Serial.println("Reading upload failed");
      }
    } else {
      Serial.println("Sensor validation failed; reading not transmitted");
    }
    lastReadingMs = millis();
  }
  delay(100);
}
