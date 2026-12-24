from datetime import datetime
from pydantic import BaseModel, Field


class DeviceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    location: str = Field(min_length=2, max_length=255)
    serial_number: str = Field(min_length=3, max_length=100)
    latitude: float | None = None
    longitude: float | None = None


class DeviceOut(BaseModel):
    id: int
    name: str
    location: str
    serial_number: str
    status: str
    firmware_version: str
    latitude: float | None
    longitude: float | None
    last_seen_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ReadingCreate(BaseModel):
    serial_number: str = Field(min_length=3, max_length=100)
    pm25: float = Field(ge=0, le=1000)
    pm10: float = Field(ge=0, le=1500)
    temperature: float = Field(ge=-20, le=60)
    humidity: float = Field(ge=0, le=100)
    source: str = Field(default="hardware", pattern="^(hardware|simulation)$")


class ReadingOut(BaseModel):
    id: int
    device_id: int
    pm25: float
    pm10: float
    temperature: float
    humidity: float
    source: str
    recorded_at: datetime

    model_config = {"from_attributes": True}


class PurifierCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    device_id: int
    authorized: bool = True
    min_runtime_seconds: int = Field(default=300, ge=0, le=86400)


class PurifierOut(BaseModel):
    id: int
    name: str
    device_id: int
    status: str
    authorized: bool
    min_runtime_seconds: int
    last_state_change: datetime | None
    last_feedback_at: datetime | None

    model_config = {"from_attributes": True}


class ControlRequest(BaseModel):
    action: str = Field(pattern="^(on|off)$")
    reason: str = Field(min_length=3, max_length=500)


class ThresholdOut(BaseModel):
    id: int
    name: str
    pm25_warning: float
    pm25_high: float
    pm25_critical: float
    pm10_warning: float
    pm10_high: float
    pm10_critical: float
    hysteresis: float

    model_config = {"from_attributes": True}


class ThresholdUpdate(BaseModel):
    pm25_warning: float = Field(ge=0)
    pm25_high: float = Field(ge=0)
    pm25_critical: float = Field(ge=0)
    pm10_warning: float = Field(ge=0)
    pm10_high: float = Field(ge=0)
    pm10_critical: float = Field(ge=0)
    hysteresis: float = Field(ge=0)


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    name: str = Field(min_length=2)
    password: str = Field(min_length=8)
    role: str = Field(default="viewer", pattern="^(viewer|operator|admin)$")
