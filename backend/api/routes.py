from datetime import datetime, timedelta
from fastapi import Depends, Header, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.config import settings
from backend.models.entities import (
    AgentDecisionLog, AgentExecution, DeviceCommunicationLog, MonitoringDevice,
    PollutionAlert, PurificationEvent, PurificationUnit, SensorReading,
    ThresholdConfiguration, User,
)
from backend.schemas.core import (
    ControlRequest, DeviceCreate, LoginRequest, PurifierCreate, PurifierOut,
    ReadingCreate, RegisterRequest, ThresholdUpdate,
)
from backend.security.auth import current_user, create_token, hash_password, require_role, verify_password


def add_routes(app):
    @app.post("/api/auth/register")
    def register(payload: RegisterRequest, db: Session = Depends(get_db)):
        if db.query(User).filter(User.email == payload.email.lower()).first():
            raise HTTPException(409, "Email already registered")
        user = User(
            email=payload.email.lower(),
            name=payload.name,
            password_hash=hash_password(payload.password),
            role=payload.role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return {"access_token": create_token(user), "token_type": "bearer", "user": {"id": user.id, "name": user.name, "role": user.role}}

    @app.post("/api/auth/login")
    def login(payload: LoginRequest, db: Session = Depends(get_db)):
        user = db.query(User).filter(User.email == payload.email.lower()).first()
        if user is None or not verify_password(payload.password, user.password_hash):
            raise HTTPException(401, "Invalid email or password")
        return {"access_token": create_token(user), "token_type": "bearer", "user": {"id": user.id, "name": user.name, "role": user.role}}

    @app.get("/api/auth/me")
    def auth_me(user=Depends(current_user)):
        return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}

    @app.get("/api/devices")
    def devices(db: Session = Depends(get_db)):
        cutoff = datetime.utcnow() - timedelta(minutes=15)
        result = []
        for device in db.query(MonitoringDevice).order_by(MonitoringDevice.name).all():
            device.status = "online" if device.last_seen_at and device.last_seen_at >= cutoff else "offline"
            db.flush()
            result.append({
                "id": device.id,
                "name": device.name,
                "location": device.location,
                "serial_number": device.serial_number,
                "status": device.status,
                "firmware_version": device.firmware_version,
                "latitude": device.latitude,
                "longitude": device.longitude,
                "last_seen_at": device.last_seen_at,
                "created_at": device.created_at,
            })
        db.commit()
        return result

    @app.post("/api/devices", status_code=201)
    def create_device(payload: DeviceCreate, db: Session = Depends(get_db), user=Depends(require_role("admin", "operator"))):
        if db.query(MonitoringDevice).filter(MonitoringDevice.serial_number == payload.serial_number).first():
            raise HTTPException(409, "Serial number already exists")
        device = MonitoringDevice(**payload.model_dump(), status="offline")
        db.add(device)
        db.commit()
        db.refresh(device)
        return device

    @app.post("/api/readings")
    def ingest_reading(
        payload: ReadingCreate,
        db: Session = Depends(get_db),
        x_device_key: str | None = Header(default=None),
    ):
        if payload.source == "hardware" and x_device_key != settings.device_api_key:
            raise HTTPException(401, "Invalid device API key")
        device = db.query(MonitoringDevice).filter(MonitoringDevice.serial_number == payload.serial_number).first()
        if device is None:
            raise HTTPException(404, "Unknown monitoring device")
        reading = SensorReading(
            device_id=device.id, pm25=payload.pm25, pm10=payload.pm10,
            temperature=payload.temperature, humidity=payload.humidity,
            source=payload.source, recorded_at=datetime.utcnow(),
        )
        device.last_seen_at = datetime.utcnow()
        device.status = "online"
        db.add(reading)
        db.add(DeviceCommunicationLog(
            device_id=device.id, direction="inbound", endpoint="/api/readings",
            payload=payload.model_dump(), success=True,
        ))
        db.commit()
        db.refresh(reading)
        threshold = db.query(ThresholdConfiguration).first()
        if threshold and payload.pm25 >= threshold.pm25_critical:
            db.add(PollutionAlert(
                device_id=device.id, severity="critical", category="high_pm25",
                message=f"Critical PM2.5 level ({payload.pm25:.1f} ug/m3) reported at {device.location}",
            ))
            db.commit()
        return reading

    @app.get("/api/readings")
    def readings(
        device_id: int | None = None,
        hours: int = Query(default=24, ge=1, le=168),
        limit: int = Query(default=500, ge=1, le=5000),
        db: Session = Depends(get_db),
    ):
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        query = db.query(SensorReading).filter(SensorReading.recorded_at >= cutoff)
        if device_id:
            query = query.filter(SensorReading.device_id == device_id)
        return query.order_by(desc(SensorReading.recorded_at)).limit(limit).all()

    @app.post("/api/simulation/tick")
    def simulation_tick(db: Session = Depends(get_db)):
        if not settings.simulation_mode:
            raise HTTPException(409, "Simulation tick is disabled while operating in hardware mode")
        import random
        created = []
        for device in db.query(MonitoringDevice).all():
            latest = db.query(SensorReading).filter(
                SensorReading.device_id == device.id
            ).order_by(desc(SensorReading.recorded_at)).first()
            pm25 = round(max(15, (latest.pm25 if latest else 70) + random.uniform(-8, 10)), 1)
            pm10 = round(pm25 * random.uniform(1.35, 1.75), 1)
            reading = SensorReading(
                device_id=device.id,
                pm25=pm25,
                pm10=pm10,
                temperature=round(random.uniform(18, 30), 1),
                humidity=round(random.uniform(35, 75), 1),
                source="simulation",
                recorded_at=datetime.utcnow(),
            )
            device.last_seen_at = datetime.utcnow()
            device.status = "online"
            db.add(reading)
            created.append({"device_id": device.id, "pm25": pm25, "pm10": pm10})
        db.commit()
        return {"mode": "simulation", "created": created}

    @app.get("/api/dashboard")
    def dashboard(db: Session = Depends(get_db)):
        devices = db.query(MonitoringDevice).all()
        cutoff = datetime.utcnow() - timedelta(minutes=15)
        online = sum(1 for d in devices if d.last_seen_at and d.last_seen_at >= cutoff)
        latest = []
        highest = None
        threshold = db.query(ThresholdConfiguration).first()
        for device in devices:
            reading = db.query(SensorReading).filter(SensorReading.device_id == device.id).order_by(desc(SensorReading.recorded_at)).first()
            if reading:
                item = {"device_id": device.id, "location": device.location, "pm25": reading.pm25, "pm10": reading.pm10,
                        "temperature": reading.temperature, "humidity": reading.humidity, "recorded_at": reading.recorded_at}
                latest.append(item)
                if highest is None or reading.pm25 > highest["pm25"]:
                    highest = item
        purifiers = db.query(PurificationUnit).all()
        active = sum(1 for p in purifiers if p.status == "on")
        alerts = db.query(PollutionAlert).filter(PollutionAlert.acknowledged == False).order_by(desc(PollutionAlert.created_at)).limit(10).all()
        return {
            "total_nodes": len(devices),
            "online_nodes": online,
            "offline_nodes": len(devices) - online,
            "active_purifiers": active,
            "highest_location": highest,
            "latest_readings": latest,
            "alerts": alerts,
            "threshold": threshold,
            "simulation_mode": settings.simulation_mode,
        }

    @app.get("/api/purifiers")
    def purifiers(db: Session = Depends(get_db)):
        return db.query(PurificationUnit).all()

    @app.post("/api/purifiers", status_code=201)
    def create_purifier(payload: PurifierCreate, db: Session = Depends(get_db), user=Depends(require_role("admin", "operator"))):
        if db.get(MonitoringDevice, payload.device_id) is None:
            raise HTTPException(404, "Monitoring device not found")
        unit = PurificationUnit(**payload.model_dump(), status="off")
        db.add(unit)
        db.commit()
        db.refresh(unit)
        return unit

    @app.post("/api/purifiers/{unit_id}/control")
    def control_purifier(
        unit_id: int,
        payload: ControlRequest,
        db: Session = Depends(get_db),
        user=Depends(require_role("admin", "operator")),
    ):
        unit = db.get(PurificationUnit, unit_id)
        if unit is None:
            raise HTTPException(404, "Purifier not found")
        if not unit.authorized:
            raise HTTPException(403, "Purifier is not authorized")
        if payload.action == "off" and unit.status == "on" and unit.last_state_change:
            elapsed = (datetime.utcnow() - unit.last_state_change).total_seconds()
            if elapsed < unit.min_runtime_seconds:
                raise HTTPException(409, f"Minimum runtime not elapsed ({int(unit.min_runtime_seconds - elapsed)} seconds remaining)")
        requested_status = payload.action
        feedback_confirmed = settings.simulation_mode
        actual_status = requested_status if settings.simulation_mode else None
        unit.status = actual_status or unit.status
        if feedback_confirmed:
            unit.last_state_change = datetime.utcnow()
            unit.last_feedback_at = datetime.utcnow()
        event = PurificationEvent(
            unit_id=unit.id,
            action=payload.action,
            requested_by=user.email,
            reason=payload.reason,
            approval_status="approved",
            actual_status=actual_status,
            feedback_confirmed=feedback_confirmed,
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return {
            "event": event,
            "recommendation": "Command sent",
            "approved_command": payload.action,
            "actual_device_state": actual_status,
            "feedback_confirmed": feedback_confirmed,
        }

    @app.post("/api/purifiers/{unit_id}/feedback")
    def purifier_feedback(
        unit_id: int,
        status_value: str = Query(alias="status", pattern="^(on|off|fault)$"),
        db: Session = Depends(get_db),
        x_device_key: str | None = Header(default=None),
    ):
        if x_device_key != settings.device_api_key:
            raise HTTPException(401, "Invalid device API key")
        unit = db.get(PurificationUnit, unit_id)
        if unit is None:
            raise HTTPException(404, "Purifier not found")
        unit.status = status_value
        unit.last_feedback_at = datetime.utcnow()
        latest = db.query(PurificationEvent).filter(PurificationEvent.unit_id == unit_id).order_by(desc(PurificationEvent.created_at)).first()
        if latest:
            latest.actual_status = status_value
            latest.feedback_confirmed = True
        db.commit()
        return {"unit_id": unit_id, "actual_status": status_value, "feedback_confirmed": True}

    @app.get("/api/thresholds")
    def thresholds(db: Session = Depends(get_db)):
        threshold = db.query(ThresholdConfiguration).first()
        if threshold is None:
            threshold = ThresholdConfiguration()
            db.add(threshold)
            db.commit()
            db.refresh(threshold)
        return threshold

    @app.put("/api/thresholds")
    def update_threshold(payload: ThresholdUpdate, db: Session = Depends(get_db), user=Depends(require_role("admin"))):
        threshold = db.query(ThresholdConfiguration).first()
        if threshold is None:
            threshold = ThresholdConfiguration()
            db.add(threshold)
        for key, value in payload.model_dump().items():
            setattr(threshold, key, value)
        threshold.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(threshold)
        return threshold

    @app.get("/api/alerts")
    def alerts(limit: int = Query(default=50, ge=1, le=500), db: Session = Depends(get_db)):
        return db.query(PollutionAlert).order_by(desc(PollutionAlert.created_at)).limit(limit).all()

    @app.post("/api/alerts/{alert_id}/acknowledge")
    def acknowledge_alert(alert_id: int, db: Session = Depends(get_db), user=Depends(require_role("admin", "operator"))):
        alert = db.get(PollutionAlert, alert_id)
        if alert is None:
            raise HTTPException(404, "Alert not found")
        alert.acknowledged = True
        db.commit()
        return alert

    @app.get("/api/analytics")
    def analytics(hours: int = Query(default=168, ge=1, le=720), db: Session = Depends(get_db)):
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        readings = db.query(SensorReading).filter(SensorReading.recorded_at >= cutoff).all()
        by_location = {}
        for reading in readings:
            device = db.get(MonitoringDevice, reading.device_id)
            key = device.location if device else "Unknown"
            bucket = by_location.setdefault(key, {"readings": 0, "pm25": 0.0, "pm10": 0.0})
            bucket["readings"] += 1
            bucket["pm25"] += reading.pm25
            bucket["pm10"] += reading.pm10
        return [
            {
                "location": location,
                "readings": values["readings"],
                "average_pm25": round(values["pm25"] / values["readings"], 2),
                "average_pm10": round(values["pm10"] / values["readings"], 2),
            }
            for location, values in by_location.items()
        ]

    @app.post("/api/agents/run")
    def run_agents(device_id: int | None = None, db: Session = Depends(get_db)):
        from backend.workflows.agent_system import run_workflow
        return run_workflow(db, device_id=device_id)

    @app.get("/api/agents/executions")
    def agent_executions(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)):
        return db.query(AgentExecution).order_by(desc(AgentExecution.started_at)).limit(limit).all()

    @app.get("/api/agents/executions/{execution_id}/logs")
    def agent_logs(execution_id: int, db: Session = Depends(get_db)):
        return db.query(AgentDecisionLog).filter(
            AgentDecisionLog.execution_id == execution_id
        ).order_by(AgentDecisionLog.created_at).all()

    @app.post("/api/assistant/query")
    def assistant_query(question: dict, db: Session = Depends(get_db)):
        text = str(question.get("question", "")).strip().lower()
        if not text:
            raise HTTPException(400, "Question is required")
        cutoff = datetime.utcnow() - timedelta(hours=24)
        latest = []
        for reading in db.query(SensorReading).filter(SensorReading.recorded_at >= cutoff).order_by(desc(SensorReading.recorded_at)).all():
            device = db.get(MonitoringDevice, reading.device_id)
            latest.append((reading, device))
        if any(term in text for term in ("highest pollution", "highest pm", "highest location", "which location")):
            if not latest:
                answer = "There are no sensor readings in the available data."
            else:
                reading, device = max(latest, key=lambda item: item[0].pm25)
                answer = f"{device.location if device else 'Unknown location'} has the highest PM2.5 in the latest 24-hour dataset: {reading.pm25:.1f} ug/m3."
        elif "purifier" in text and any(term in text for term in ("failed", "respond", "not respond")):
            failed = db.query(PurificationEvent).filter(PurificationEvent.feedback_confirmed == False).count()
            answer = f"There are {failed} purifier events without confirmed feedback." if failed else "No purifier event currently lacks confirmed feedback."
        elif ("node" in text or "device" in text) and any(term in text for term in ("attention", "offline", "requires")):
            cutoff_online = datetime.utcnow() - timedelta(minutes=15)
            offline = [d.location for d in db.query(MonitoringDevice).all() if not d.last_seen_at or d.last_seen_at < cutoff_online]
            answer = "All monitoring nodes are currently responsive." if not offline else "Nodes requiring attention: " + ", ".join(offline) + "."
        elif any(term in text for term in ("trend", "increasing", "decreasing", "change")):
            if len(latest) < 2:
                answer = "There is insufficient data to determine a trend."
            else:
                newest = latest[0][0].pm25
                oldest = latest[-1][0].pm25
                direction = "increasing" if newest > oldest else "decreasing" if newest < oldest else "stable"
                answer = f"The latest overall PM2.5 readings are {direction}; latest {newest:.1f} ug/m3 and 24-hour sample edge {oldest:.1f} ug/m3."
        elif "today" in text or "daily" in text or "report" in text:
            result = db.query(SensorReading).filter(SensorReading.recorded_at >= datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)).all()
            average = round(sum(r.pm25 for r in result) / len(result), 1) if result else 0
            answer = f"Today's dataset has {len(result)} readings with an average PM2.5 of {average:.1f} ug/m3."
        elif "purifier" in text and any(term in text for term in ("activated", "turned on", "why")):
            event = db.query(PurificationEvent).order_by(desc(PurificationEvent.created_at)).first()
            answer = event.reason if event else "No purifier activation has been recorded."
        else:
            from backend.workflows.agent_system import run_workflow
            workflow = run_workflow(db, question=text)
            answer = workflow["report"]["reason"] + " " + workflow["report"]["recommendation"].capitalize() + " purification is recommended."
        return {"question": text, "answer": answer}
