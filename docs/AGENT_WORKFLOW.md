# Agent Workflow

```text
OBSERVE -> ANALYZE -> PLAN -> VALIDATE -> EXECUTE -> VERIFY -> REPORT
```

Each execution is persisted in `AgentExecution`, and every stage creates `AgentDecisionLog` records containing input reference, agent name, stage and structured output.
