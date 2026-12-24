from datetime import datetime
from typing import TypedDict
from sqlalchemy import desc
from sqlalchemy.orm import Session
from langgraph.graph import END, StateGraph
from backend.models.entities import (
    AgentDecisionLog, AgentExecution, MonitoringDevice, PollutionAlert,
    PurificationEvent, PurificationUnit, SensorReading, ThresholdConfiguration,
)


class AgentState(TypedDict, total=False):
    db: Session
    device_id: int | None
    stage: str
    readings: list
    highest: dict | None
    analysis: dict
    plan: dict
    validation: dict
    execution: dict
    verification: dict
    report: dict
    execution_id: int
    completed: bool
    question: str | None


def observe(state: AgentState) -> AgentState:
    db = state["db"]
    cutoff = datetime.utcnow().replace(second=0, microsecond=0)
    query = db.query(SensorReading)
    if state.get("device_id"):
        query = query.filter(SensorReading.device_id == state["device_id"])
    readings = query.order_by(desc(SensorReading.recorded_at)).limit(50).all()
    state["readings"] = [
        {
            "device_id": r.device_id,
            "pm25": r.pm25,
            "pm10": r.pm10,
            "temperature": r.temperature,
            "humidity": r.humidity,
            "recorded_at": r.recorded_at.isoformat(),
            "source": r.source,
        }
        for r in readings
    ]
    state["stage"] = "observe"
    return state


def analyze(state: AgentState) -> AgentState:
    db = state["db"]
    threshold = db.query(ThresholdConfiguration).first()
    pm25_critical = threshold.pm25_critical if threshold else 125
    pm25_high = threshold.pm25_high if threshold else 90
    highest = None
    for reading in state["readings"]:
        device = db.get(MonitoringDevice, reading["device_id"])
        item = {
            **reading,
            "location": device.location if device else "Unknown",
            "status": "offline" if not device or not device.last_seen_at else "online",
        }
        if highest is None or reading["pm25"] > highest["pm25"]:
            highest = item
    value = highest["pm25"] if highest else 0
    severity = "critical" if value >= pm25_critical else "high" if value >= pm25_high else "moderate"
    state["highest"] = highest
    state["analysis"] = {
        "severity": severity,
        "highest_pm25": value,
        "location": highest["location"] if highest else "No readings",
        "sample_count": len(state["readings"]),
    }
    state["stage"] = "analyze"
    return state


def plan(state: AgentState) -> AgentState:
    severity = state["analysis"]["severity"]
    recommendation = "activate" if severity in ("high", "critical") else "hold"
    state["plan"] = {
        "recommendation": recommendation,
        "reason": f"Highest observed PM2.5 is {state['analysis']['highest_pm25']:.1f} ug/m3 ({severity}).",
        "priority": "critical" if severity == "critical" else "normal",
    }
    state["stage"] = "plan"
    return state


def validate(state: AgentState) -> AgentState:
    db = state["db"]
    highest = state["highest"]
    units = db.query(PurificationUnit).all()
    authorized = [
        unit for unit in units
        if unit.authorized and highest and unit.device_id == highest["device_id"]
    ]
    state["validation"] = {
        "authorized_unit_ids": [unit.id for unit in authorized],
        "interlock_passed": bool(authorized) and state["plan"]["recommendation"] == "activate",
    }
    state["stage"] = "validate"
    return state


def execute(state: AgentState) -> AgentState:
    db = state["db"]
    from backend.config import settings
    actions = []
    if state["validation"]["interlock_passed"]:
        for unit_id in state["validation"]["authorized_unit_ids"]:
            unit = db.get(PurificationUnit, unit_id)
            if unit and unit.status != "on":
                unit.status = "on" if settings.simulation_mode else "pending"
                unit.last_state_change = datetime.utcnow() if settings.simulation_mode else unit.last_state_change
                unit.last_feedback_at = datetime.utcnow() if settings.simulation_mode else unit.last_feedback_at
                event = PurificationEvent(
                    unit_id=unit.id,
                    action="on",
                    requested_by="agent-workflow",
                    reason=state["plan"]["reason"],
                    approval_status="approved",
                    actual_status=unit.status,
                    feedback_confirmed=settings.simulation_mode,
                )
                db.add(event)
                actions.append({"unit_id": unit.id, "action": "on", "feedback_confirmed": settings.simulation_mode})
    else:
        actions.append({"action": "hold", "reason": "No safety interlock or critical threshold met"})
    db.commit()
    state["execution"] = {"actions": actions}
    state["stage"] = "execute"
    return state


def verify(state: AgentState) -> AgentState:
    db = state["db"]
    actions = state["execution"]["actions"]
    verified = []
    for action in actions:
        unit_id = action.get("unit_id")
        if unit_id:
            unit = db.get(PurificationUnit, unit_id)
            verified.append({
                "unit_id": unit_id,
                "actual_status": unit.status if unit else None,
                "feedback_confirmed": bool(unit and unit.last_feedback_at),
            })
    state["verification"] = {"results": verified}
    state["stage"] = "verify"
    return state


def report(state: AgentState) -> AgentState:
    state["report"] = {
        "generated_at": datetime.utcnow().isoformat(),
        "analysis": state["analysis"],
        "recommendation": state["plan"]["recommendation"],
        "reason": state["plan"]["reason"],
        "execution": state["execution"],
        "verification": state["verification"],
    }
    state["stage"] = "report"
    state["completed"] = True
    return state


def record_decision(db: Session, execution_id: int, stage: str, agent: str, state: AgentState) -> None:
    output = {
        key: state.get(key)
        for key in ("readings", "analysis", "highest", "plan", "validation", "execution", "verification", "report")
        if state.get(key) is not None
    }
    db.add(AgentDecisionLog(
        execution_id=execution_id,
        stage=stage,
        agent_name=agent,
        input_reference=f"execution:{execution_id}",
        output=output,
    ))
    db.commit()


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("sensor_monitor", observe)
    graph.add_node("pollution_analysis", analyze)
    graph.add_node("decision_making", plan)
    graph.add_node("purification_action", validate)
    graph.add_node("action_execution", execute)
    graph.add_node("verification", verify)
    graph.add_node("reporting", report)
    graph.set_entry_point("sensor_monitor")
    graph.add_edge("sensor_monitor", "pollution_analysis")
    graph.add_edge("pollution_analysis", "decision_making")
    graph.add_edge("decision_making", "purification_action")
    graph.add_edge("purification_action", "action_execution")
    graph.add_edge("action_execution", "verification")
    graph.add_edge("verification", "reporting")
    graph.add_edge("reporting", END)
    return graph.compile()


def run_workflow(db: Session, device_id: int | None = None, question: str | None = None) -> dict:
    execution = AgentExecution(
        workflow="observe-analyze-plan-validate-execute-verify-report",
        status="running",
        input_snapshot={"device_id": device_id, "question": question},
        output_snapshot={},
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)
    state = {"db": db, "device_id": device_id, "question": question, "execution_id": execution.id}
    try:
        result = build_graph().invoke(state)
        for stage, agent in [
            ("observe", "Sensor Monitoring Agent"),
            ("analyze", "Pollution Analysis Agent"),
            ("plan", "Decision-Making Agent"),
            ("validate", "Purification Action Agent"),
            ("execute", "Purification Action Agent"),
            ("verify", "Verification Agent"),
            ("report", "Reporting Agent"),
        ]:
            record_decision(db, execution.id, stage, agent, result)
        execution.status = "completed"
        execution.output_snapshot = result["report"]
        execution.completed_at = datetime.utcnow()
        db.commit()
        return {"execution_id": execution.id, "status": execution.status, "report": result["report"]}
    except Exception as exc:
        execution.status = "failed"
        execution.output_snapshot = {"error": str(exc)}
        execution.completed_at = datetime.utcnow()
        db.commit()
        raise
