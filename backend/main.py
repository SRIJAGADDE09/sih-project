from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from backend.config import settings
from backend.database import Base, engine
from backend.models import entities  # noqa: F401
from backend.database import SessionLocal
from backend.api.routes import add_routes
from backend.iot.simulator import seed_simulation
from backend.models.entities import PurificationUnit, ThresholdConfiguration, User
from backend.security.auth import hash_password

Base.metadata.create_all(bind=engine)
_startup_db = SessionLocal()
try:
    if settings.simulation_mode:
        seed_simulation(_startup_db)
    if _startup_db.query(User).count() == 0:
        _startup_db.add(User(
            email="admin@smartair.local",
            name="Local Administrator",
            password_hash=hash_password("admin123"),
            role="admin",
        ))
    if _startup_db.query(ThresholdConfiguration).count() == 0:
        _startup_db.add(ThresholdConfiguration())
    _startup_db.commit()
finally:
    _startup_db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if settings.simulation_mode:
            seed_simulation(db)
        if db.query(User).count() == 0:
            db.add(User(
                email="admin@smartair.local",
                name="Local Administrator",
                password_hash=hash_password("admin123"),
                role="admin",
            ))
        if db.query(ThresholdConfiguration).count() == 0:
            db.add(ThresholdConfiguration())
        db.commit()
        if db.query(PurificationUnit).count() == 0:
            from backend.models.entities import MonitoringDevice
            for device in db.query(MonitoringDevice).all():
                db.add(PurificationUnit(
                    name=f"Purifier - {device.location}",
                    device_id=device.id,
                    status="off",
                    authorized=True,
                ))
            db.commit()
    finally:
        db.close()
    yield


app = FastAPI(
    title="Smart Air Purification API",
    description="Decentralized monitoring, safety-validated purification control and agentic analysis.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[value.strip() for value in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="frontend", html=True), name="frontend")
add_routes(app)


@app.get("/", include_in_schema=False)
def frontend():
    return FileResponse("frontend/index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "environment": settings.app_env, "simulation_mode": settings.simulation_mode}
