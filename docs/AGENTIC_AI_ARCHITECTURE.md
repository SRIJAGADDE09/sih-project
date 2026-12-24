# Agentic AI Architecture

The system has six specialized deterministic agents coordinated by LangGraph:

1. Sensor Monitoring Agent validates timestamps and readings.
2. Pollution Analysis Agent computes severity and location ranking.
3. Decision-Making Agent recommends hold or activation.
4. Purification Action Agent applies authorization and interlocks.
5. Verification Agent compares requested and confirmed state.
6. Reporting Agent summarizes evidence and actions.

No LLM directly sends electrical commands. The rule engine controls all actuation decisions and is replaceable with a configurable provider later.
