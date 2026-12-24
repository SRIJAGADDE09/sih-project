# Smart Air Purification - Delhi NCR

A complete FastAPI and responsive web application for decentralized air-quality monitoring, simulated or hardware-based sensor ingestion, deterministic purification safety, a LangGraph multi-agent workflow, alerts, analytics, and ESP32 integration.

## Status

- [x] FastAPI backend and SQLite database
- [x] Authentication and role checks
- [x] Monitoring devices, readings and purge units
- [x] Sensor simulation and ESP32 HTTP firmware
- [x] Safety thresholds and hysteresis
- [x] Manual and agent-requested purifier control
- [x] LangGraph Observe -> Analyze -> Plan -> Validate -> Execute -> Verify -> Report workflow
- [x] Responsive dashboard, charts, analytics and AI assistant
- [x] REST API documentation
- [x] Unit and API tests
- [x] Technical documentation
- [x] Live Streamlit interface with 15-second simulated refresh
- [x] Improved data-grounded assistant intent handling

## Run

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000/` and Swagger at `http://127.0.0.1:8000/docs`.

### Streamlit interface

Keep the FastAPI server running, then start Streamlit in a second terminal:

```powershell
python -m streamlit run streamlit_app.py --server.address 127.0.0.1 --server.port 8501
```

Open `http://127.0.0.1:8501/`. Set `AIRGUARD_API_URL` if the API is hosted somewhere other than `http://127.0.0.1:8000`.

The initial simulation creates three monitoring nodes, historical readings and a local admin account:

- Email: `admin@smartair.local`
- Password: `admin123`

Change these credentials outside local development.

Use the dashboard's **Sign in** button for purifier controls and administrator settings.

## Test

```powershell
python -m pytest -q
```

## Safety and simulation

`SIMULATION_MODE=true` explicitly marks generated readings and confirmed simulated actuator feedback. Purifier feedback is never claimed in hardware mode until `/api/purifiers/{unit_id}/feedback` receives authenticated device feedback. The firmware includes no synthetic sensor data.

## Documentation

- [PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md)
- [PROBLEM_STATEMENT.md](docs/PROBLEM_STATEMENT.md)
- [OBJECTIVES_AND_SCOPE.md](docs/OBJECTIVES_AND_SCOPE.md)
- [SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md)
- [AGENTIC_AI_ARCHITECTURE.md](docs/AGENTIC_AI_ARCHITECTURE.md)
- [AGENT_WORKFLOW.md](docs/AGENT_WORKFLOW.md)
- [IOT_HARDWARE_DOCUMENTATION.md](docs/IOT_HARDWARE_DOCUMENTATION.md)
- [SOFTWARE_TECHNOLOGY_STACK.md](docs/SOFTWARE_TECHNOLOGY_STACK.md)
- [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md)
- [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)
- [AUTOMATION_AND_SAFETY.md](docs/AUTOMATION_AND_SAFETY.md)
- [INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md)
- [USER_GUIDE.md](docs/USER_GUIDE.md)
- [TESTING_REPORT.md](docs/TESTING_REPORT.md)
- [FUTURE_ENHANCEMENTS.md](docs/FUTURE_ENHANCEMENTS.md)
