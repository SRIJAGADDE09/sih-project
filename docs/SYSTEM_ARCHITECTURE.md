# System Architecture

```text
ESP32 / Sensor driver -> HTTP REST -> FastAPI validation
                                     |
                                     v
SQLite <- SQLAlchemy <- API and safety services
                                     |
                                     v
LangGraph observe/analyze/plan/validate/execute/verify/report
                                     |
                                     v
Bootstrap-less responsive HTML/JS dashboard
```

The data flow is organized as sensor/edge, communication, backend, agent, automation, and application layers.
