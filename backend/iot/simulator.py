import random
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from backend.models.entities import MonitoringDevice, SensorReading


LOCATIONS = [
    ("Delhi - Anand Vihar", "DEL-AV-001", 28.6469, 77.3155),
    ("Delhi - Lodhi Road", "DEL-LR-002", 28.5890, 77.2273),
    ("Noida - Sector 62", "NOI-S62-003", 28.6139, 77.3639),
]


def seed_simulation(db: Session) -> None:
    if db.query(MonitoringDevice).count() > 0:
        return
    for name, serial, lat, lon in LOCATIONS:
        device = MonitoringDevice(
            name=name,
            location=name,
            serial_number=serial,
            status="online",
            firmware_version="SIM-1.0.0",
            latitude=lat,
            longitude=lon,
            last_seen_at=datetime.utcnow(),
        )
        db.add(device)
        db.flush()
        for hours in range(24):
            recorded = datetime.utcnow() - timedelta(hours=hours)
            pm25 = round(random.uniform(55, 145), 1)
            pm10 = round(pm25 * random.uniform(1.35, 1.8), 1)
            db.add(SensorReading(
                device_id=device.id,
                pm25=pm25,
                pm10=pm10,
                temperature=round(random.uniform(18, 28), 1),
                humidity=round(random.uniform(35, 75), 1),
                source="simulation",
                recorded_at=recorded,
            ))
    db.commit()
