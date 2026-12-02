#include <Arduino.h>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>

// Cấu hình Wi-Fi & Edge Server IP
#include "config_local.h"

// Chân điều khiển động cơ L298N & cảm biến siêu âm HC-SR04 (Fallback)
#define PIN_ENA 14
#define PIN_IN1 27
#define PIN_IN2 26
#define PIN_TRIG 5
#define PIN_ECHO 18

WebSocketsClient webSocket;

float readUltrasonicCm() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  long duration = pulseIn(PIN_ECHO, HIGH, 20000);
  return duration > 0 ? (duration * 0.034f / 2.0f) : 999.0f;
}

void setMotorState(bool moveForward) {
  if (moveForward) {
    digitalWrite(PIN_IN1, HIGH);
    digitalWrite(PIN_IN2, LOW);
    analogWrite(PIN_ENA, 180);
  } else {
    digitalWrite(PIN_IN1, LOW);
    digitalWrite(PIN_IN2, LOW);
    analogWrite(PIN_ENA, 0);
  }
}

void onWebSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
  if (type == WStype_TEXT) {
    JsonDocument doc;
    if (deserializeJson(doc, payload, length) == DeserializationError::Ok) {
      const char* status = doc["status"] | "MOVING";
      if (strcmp(status, "EMERGENCY_STOP") == 0) {
        setMotorState(false);
        Serial.println("[URLLC] EMERGENCY STOP TRIGGERED!");
      } else {
        setMotorState(true);
      }
    }
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_ENA, OUTPUT);
  pinMode(PIN_IN1, OUTPUT);
  pinMode(PIN_IN2, OUTPUT);
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);

  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\n[AGV] WiFi Connected.");

  String path = String("/ws/agv/") + AGV_ID;
  webSocket.begin(EDGE_HOST, EDGE_PORT, path.c_str());
  webSocket.onEvent(onWebSocketEvent);
  webSocket.setReconnectInterval(2000);
}

void loop() {
  webSocket.loop();
  float distCm = readUltrasonicCm();
  // Fallback an toàn cục bộ nếu mất kết nối Edge Server
  if (distCm < 20.0f) {
    setMotorState(false);
  }
  delay(50);
}
