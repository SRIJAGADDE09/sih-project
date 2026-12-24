# Database Design

Entities include users, monitoring devices, sensor readings, purification units, purification events, pollution alerts, threshold configuration, agent executions and logs, and device communication logs.

Relationships:
- MonitoringDevice -> SensorReading
- MonitoringDevice -> PurificationUnit
- PurificationUnit -> PurificationEvent
- AgentExecution -> AgentDecisionLog
