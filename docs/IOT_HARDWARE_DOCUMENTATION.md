# IoT Hardware Documentation

The ESP32 firmware transmits JSON over HTTP and authenticates with `X-Device-Key`. Sensor driver code is intentionally adapter-specific and not a claim of a real sensor implementation. Replace `readConfiguredSensors` only after selecting a compatible and calibrated particulate sensor, temperature/humidity sensor and electrical supply.

`WIFI_SSID`, `WIFI_PASSWORD`, backend host, port and device serial must be configured. The firmware has reconnect retries and rejects unvalidated readings. Relay and motor-driver wiring must be validated by a hardware-qualified person and must include an independent fail-safe interlock.
