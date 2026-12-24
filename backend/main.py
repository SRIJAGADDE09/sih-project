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
from backend.models.entities import MonitoringDevice, PurificationUnit, ThresholdConfiguration, User
from backend.security.auth import hash_password


def initialize_database() -> None:
    if settings.app_env == "production":
        if settings.jwt_secret == "change-this-development-secret-with-at-least-32-characters":
            raise RuntimeError("Set a generated JWT_SECRET before production startup.")
        if settings.device_api_key == "change-this-device-key" or len(settings.device_api_key) < 32:
            raise RuntimeError("Set a generated DEVICE_API_KEY of at least 32 characters before production startup.")
        if len(settings.initial_admin_password) < 16 or settings.initial_admin_password == "admin123":
            raise RuntimeError("Set a strong INITIAL_ADMIN_PASSWORD of at least 16 characters before production startup.")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if settings.simulation_mode:
            seed_simulation(db)
        if db.query(User).count() == 0:
            db.add(User(
                email=settings.initial_admin_email.lower(),
                name="Local Administrator",
                password_hash=hash_password(settings.initial_admin_password),
                role="admin",
            ))
        if db.query(ThresholdConfiguration).count() == 0:
            db.add(ThresholdConfiguration())
        db.commit()
        if db.query(PurificationUnit).count() == 0:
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


initialize_database()


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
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
