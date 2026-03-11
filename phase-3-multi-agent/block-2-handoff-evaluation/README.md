# Block 3.2: Handoff & Evaluation

## The Handoff Pattern

Block 3.1 introduced the supervisor pattern: a central LLM routes
between sub-agents. But what if the sequence is known at design time?
Then you don't need a routing LLM -- fixed graph edges are sufficient.

```
Handoff
  START → log_analyst → runbook_agent → reporter → END
  - Fixed edges like Pattern A, but with sub-agents instead of simple nodes
  - No routing LLM, no supervisor overhead
  - Deterministic, cheap, but inflexible
```

The difference from Pattern A: In the handoff, each node is an independent
sub-graph with its own LLM call and its own state -- not a simple
Python function. This is worthwhile when the individual steps are complex enough
to justify their own prompts, structured outputs, or tool calls.

**Suitable for:** Known, linear processes -- ETL pipelines, document
processing (extraction → validation → storage), invoice processing.

### Error Handling in Handoff

With the supervisor, the check happens *before* a node is called -- on
errors, the node is skipped. In handoff, every node runs, checks
the feedback itself, and then exits. This leads to a copy-paste problem:
`if state.get("feedback"): return ...` must be replicated in every downstream node.
The cleaner solution: a conditional edge after the first
node that jumps directly to an `error_reporter` and then to END on error.

## Evaluation: Three Patterns Compared

To understand when which pattern makes sense, an
evaluation framework compares Handoff with two known patterns on the same
test cases -- not through theory, but through measurable metrics.

```
Pattern B: Single Agent
  START → agent ⇄ tools → extract → END
  - LLM decides everything (which tool, how often, in what order)
  - Flexible, but a black box
```
**Suitable for:** Exploratory research, unstructured tasks,
chatbots, code assistants that decide themselves which files to read.

```
Pattern C: Supervisor (Block 3.1)
  START → supervisor → log_analyst → supervisor → runbook_agent → supervisor → reporter → END
  - Central LLM routes between sub-agents
  - Flexible and controllable, but overhead from supervisor calls
```
**Suitable for:** Workflows with variable flow, where steps need to be skipped
or repeated -- e.g., incident response with feedback loop,
content pipeline (research → writing → review, but review can loop back).

## Why Structured Outputs?

Block 3.1 showed: Free LLM output hallucinates. The reporter invented
commands that were not in the runbook. The solution is
`with_structured_output(PydanticModel)` for every agent whose output
is further processed.

```python
class LogAnalysis(BaseModel):
    category: Literal["oom", "timeout", "unknown"]
    severity: Literal["critical", "high", "medium", "low"]
    patterns: list[str]   # only what is in the logs
    summary: str

analysis = llm.with_structured_output(LogAnalysis).invoke(messages)
```

The LLM can only fill in what the schema allows. Hallucinated fields
(e.g., non-existent PR numbers) have no place.

**Limitation:** `with_structured_output` is not equally well suited for all
patterns. With the single agent, the LLM works in a
conversation loop and needs the freedom to formulate intermediate thoughts.
Structured output would force every step into a schema
and disrupt the tool-call logic. The cleaner solution: structured output
only in the final extraction step, when the conversation is complete.

## LLM-as-Judge

The evaluation combines rule-based checks with an LLM judge:

```
Rule-based:
  correct_category  → category == expected_category
  has_keyword       → expected_keyword in report (case-insensitive)

LLM-as-Judge (scale 1-5):
  5 = Complete, correct category, clear measures, no hallucinations
  4 = Largely complete, minor gaps
  3 = Correct category, measures incomplete
  2 = Category wrong or important information missing
  1 = Unusable
```

The judge evaluates what regex cannot: Is the diagnosis factually
correct? Are the measures actionable?

## The Fourth Pattern: Swarm

Not implemented in this block, but conceptually important.

In the swarm pattern, agents hand over control not through graph edges
(handoff) or a central supervisor, but through **tool calls**:
Each agent has `transfer_to_X` tools and decides itself who to
hand over to.

```
Agent A → calls transfer_to_B() → Agent B takes over
Agent B → calls transfer_to_C() → Agent C takes over
Agent C → calls transfer_to_A() → back to A
```

The routing *emerges* from individual decisions -- no central
overview, no fixed graph. Technically, the mechanism is identical to
Pattern B (`bind_tools` + tool call) -- except that the tools are `transfer_to_X`
instead of data access. This makes Swarm more flexible than Handoff, but
just as opaque as Single Agent.

**Suitable for:** Many specialized agents with dynamic, unpredictable
dependencies (customer support, medical triage,
code review with multiple specialists).

| Pattern | Routing Decision | Who Decides | Transparency |
|---------|------------------|-------------|--------------|
| Handoff | Graph edges (fixed) | Developer | High |
| Supervisor (C) | LLM routing | Central supervisor | Medium |
| Single Agent (B) | LLM internal | One LLM | Low |
| Swarm | Tool calls | Each agent itself | Low |

LangGraph supports Swarm via the `langgraph-swarm` package.

## When to Use Which Pattern?

| Situation | Recommendation |
|-----------|---------------|
| Sequence known at design time | Handoff |
| Sequence varies depending on input | Supervisor (Pattern C) |
| Task is exploratory, non-deterministic | Single Agent (Pattern B) |
| Many agents, dynamic dependencies | Swarm |
| Production, audit requirements | Handoff or Supervisor (explicit state) |

## Key Takeaway

**Handoff = Supervisor without routing overhead.**

Three LLM calls instead of five (no supervisor between steps).
In exchange, no central control -- every deviation from the happy path must be
encoded in the graph edges themselves.

## Lessons Learned

**Handoff is neither Supervisor nor Swarm.** In the handoff pattern,
agents hand over control directly to the next agent -- without
a central router. But the control flow is fixed: the edges are wired at
design time by the developer, not at runtime by an
LLM. This makes Handoff deterministic and easy to debug -- and unsuitable
for cases where the sequence depends on the input.

Swarm takes it one step further: Each agent decides itself via
`transfer_to_X` tool calls who to hand over to. Routing emerges from
individual decisions instead of a plan. This is more powerful, but harder
to understand and debug -- no central overview, no fixed graph.

**Structured output is the solution for hallucination in pipelines.** Block
3.1 showed what happens when agents produce free text: the
reporter invents commands and PR numbers that never existed. With
`with_structured_output(PydanticModel)`, the LLM can only fill in what
the schema allows -- hallucinated fields have structurally no place.
This is especially important in pipelines, where the output of one agent is the
input of the next. Errors propagate.

**LLM-as-Judge and regex are complementary, not competing.**
Rule-based checks (correct category, keyword present) are
deterministic and CI/CD-compatible. The LLM judge evaluates what regex
cannot: factual correctness, actionability of the measures, absence of
hallucinations. Both together give a complete picture.

**The evaluation metric must match the pattern.** The single agent scored
0/10 on "correct category" -- not because it classifies incorrectly, but
because it never writes `error_category` to the state. The classification
happens internally in the LLM context, not as an explicit state field. A
state-field metric is not applicable for black-box patterns. The LLM judge
is the more honest metric for the single agent, because it evaluates the output
on its content -- not whether an internal field was set.

## Directory Structure

```
block-2-handoff-evaluation/
  state.py             # IncidentState (shared across all patterns)
  handoff_graph.py     # Handoff: fixed pipeline
  single_agent.py      # Pattern B: bind_tools + ToolNode
  main.py              # Entry point: starts evaluation
  requirements.txt
  evaluation/
    __init__.py
    test_cases.py      # 10 test cases (5x OOM, 5x timeout)
    evaluator.py       # Metrics + LLM-as-Judge + comparison table
  simulation/
    logs/
      oom.log          # OOM scenario
      timeout.log      # Timeout scenario
    runbooks/
      oom.md
      timeout.md
```

## Setup

```bash
pip install -r requirements.txt
# Set ANTHROPIC_API_KEY in .env
```

## Execution

```bash
python main.py
```
