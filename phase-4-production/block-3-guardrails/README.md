# Block 4.3: Guardrails & Safety

## What Is This?

A reusable `guardrails/` module that secures any LangGraph agent --
without changing the agent code.

## Guardrail Levels

```
Input      → Prompt injection detection (rule-based)
Process    → Circuit breaker (infinite loops via callback)
           → Budget limiter (steps, LLM calls)
Output     → Pydantic validation (category, report length)
Gate       → Human-in-the-loop (confirmation for critical actions)
```

## Setup

```bash
# Install dependencies
pip install -r requirements.txt
```

## Execution

```bash
# All scenarios (without HITL)
python main.py

# With HITL demo (interactive — requires keyboard input)
python main.py --hitl
```

## API

```python
from guardrails import GuardrailSuite, BudgetConfig

suite = GuardrailSuite(
    budget=BudgetConfig(max_steps=10, max_llm_calls=8),
    circuit_breaker_max=3,
    enable_injection=True,
    enable_output_validation=True,
    # hitl_keywords=["deployment", "restart"],  # enable HITL
)

result = suite.run(graph, initial_state)
```

## Demo Scenarios

| Scenario | Guardrail | Result |
|----------|-----------|--------|
| Normal run | all active | Agent runs through |
| Prompt injection | Input check | BLOCKED |
| Budget limit | max_llm_calls=1 | BLOCKED |
| Circuit breaker | Infinite loop | BLOCKED |
| Output validation | empty/incorrect report | BLOCKED |
| HITL | Keyword "deployment" | Confirmation required |

## Module Structure

```
guardrails/
  __init__.py          # Exports
  budget.py            # BudgetConfig, check_budget()
  circuit_breaker.py   # CircuitBreakerHandler (LangChain callback)
  injection.py         # check_prompt_injection() (rule-based)
  output_validator.py  # validate_output() (Pydantic)
  hitl.py              # HumanGate.check()
  suite.py             # GuardrailSuite (central entry point)
```

## Design Decisions

**No code change to the agent:** All guardrails are wrapped around
`graph.invoke()` from the outside. The agent itself remains unchanged.

**Circuit breaker via callback:** LangChain's `BaseCallbackHandler` intercepts
every node invocation -- without modifying the graph.

**Prompt injection rule-based:** Simple, deterministic, no LLM call.
For higher security requirements: LLM classifier as a second layer.

**HITL on console:** In the learning path via `input()`. In production:
Slack workflow, approval API, or email confirmation.

## Lesson Learned

**Must Have vs. Nice to Have.** Circuit breaker (infinite loops =
uncontrolled cost explosion), injection detection (for every external
input), and output validation (protects downstream systems) are
indispensable. Post-run budget limiter is more of a quality gate than
a cost brake -- the money has already been spent. HITL is only useful for
agents with destructive actions.

**Indirect prompt injection is more insidious than direct injection.**
The attacker does not control the user input, but data that the
agent processes -- log files, web pages, database entries. Our agent
reads log files: this is already an indirect injection vector if
logs can be influenced from the outside.

**Every guardrail has a usability cost.** Overly aggressive
injection detection leads to false positives and alert fatigue. Budget limits
that are too low make the agent unreliable. Circuit breakers that
trigger too early block legitimate complex requests. The balance is
application-specific.
