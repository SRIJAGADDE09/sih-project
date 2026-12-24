from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MonitoringDevice(Base):
    __tablename__ = "monitoring_devices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    location: Mapped[str] = mapped_column(String(255), index=True)
    serial_number: Mapped[str] = mapped_column(String(100), unique=True)
    status: Mapped[str] = mapped_column(String(32), default="offline")
    firmware_version: Mapped[str] = mapped_column(String(32), default="unknown")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    readings = relationship("SensorReading", back_populates="device", cascade="all, delete-orphan")
    purifiers = relationship("PurificationUnit", back_populates="device", cascade="all, delete-orphan")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("monitoring_devices.id"), index=True)
    pm25: Mapped[float] = mapped_column(Float)
    pm10: Mapped[float] = mapped_column(Float)
    temperature: Mapped[float] = mapped_column(Float)
    humidity: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(32), default="simulation")
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    device = relationship("MonitoringDevice", back_populates="readings")


class PurificationUnit(Base):
    __tablename__ = "purification_units"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    device_id: Mapped[int] = mapped_column(ForeignKey("monitoring_devices.id"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="off")
    authorized: Mapped[bool] = mapped_column(Boolean, default=True)
    min_runtime_seconds: Mapped[int] = mapped_column(Integer, default=300)
    last_state_change: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_feedback_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    device = relationship("MonitoringDevice", back_populates="purifiers")
    events = relationship("PurificationEvent", back_populates="unit", cascade="all, delete-orphan")


class PurificationEvent(Base):
    __tablename__ = "purification_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("purification_units.id"), index=True)
    action: Mapped[str] = mapped_column(String(16))
    requested_by: Mapped[str] = mapped_column(String(64))
    reason: Mapped[str] = mapped_column(Text)
    approval_status: Mapped[str] = mapped_column(String(32), default="approved")
    actual_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    feedback_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    unit = relationship("PurificationUnit", back_populates="events")


class PollutionAlert(Base):
    __tablename__ = "pollution_alerts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int | None] = mapped_column(ForeignKey("monitoring_devices.id"), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), index=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    message: Mapped[str] = mapped_column(Text)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ThresholdConfiguration(Base):
    __tablename__ = "threshold_configurations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), default="Delhi NCR")
    pm25_warning: Mapped[float] = mapped_column(Float, default=60)
    pm25_high: Mapped[float] = mapped_column(Float, default=90)
    pm25_critical: Mapped[float] = mapped_column(Float, default=125)
    pm10_warning: Mapped[float] = mapped_column(Float, default=100)
    pm10_high: Mapped[float] = mapped_column(Float, default=150)
    pm10_critical: Mapped[float] = mapped_column(Float, default=250)
    hysteresis: Mapped[float] = mapped_column(Float, default=10)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workflow: Mapped[str] = mapped_column(String(64), default="observe-analyze-plan-validate-execute-verify-report")
    status: Mapped[str] = mapped_column(String(32))
    input_snapshot: Mapped[dict] = mapped_column(JSON)
    output_snapshot: Mapped[dict] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AgentDecisionLog(Base):
    __tablename__ = "agent_decision_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("agent_executions.id"), index=True)
    stage: Mapped[str] = mapped_column(String(32), index=True)
    agent_name: Mapped[str] = mapped_column(String(64))
    input_reference: Mapped[str] = mapped_column(Text)
    output: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DeviceCommunicationLog(Base):
    __tablename__ = "device_communication_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("monitoring_devices.id"), index=True)
    direction: Mapped[str] = mapped_column(String(16))
    endpoint: Mapped[str] = mapped_column(String(255))
    payload: Mapped[dict] = mapped_column(JSON)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
