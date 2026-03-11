"""
agent_patterns.py – Core components and architectural patterns of an AI agent

This module contains minimal skeleton implementations of the
core components (ReAct loop, Tool Use) and optional architectural patterns
(Explicit Planning, Reflection) of an AI agent.

Core components vs. architectural patterns:
    - ReAct loop and Tool Use are essential – without them it is not an agent.
    - Planning and Reflection are optional extensions that build on the
      core components.

Runnable versions follow in Block 1.2 (ReAct agent from scratch).

Prerequisites:
    pip install anthropic  # or: pip install openai

Block: Phase 1, Block 1 – Anatomy of an Agent
"""

from typing import Any
from dataclasses import dataclass, field

# =============================================================================
# Shared base structures
# =============================================================================

@dataclass
class ToolCall:
    """Represents a tool call made by the LLM."""
    name: str
    parameters: dict[str, Any]


@dataclass
class ToolResult:
    """Represents the result of a tool call."""
    tool_name: str
    result: Any
    success: bool = True
    error: str | None = None


@dataclass
class AgentStep:
    """A single step in the agent loop – for logging/tracing."""
    step_number: int
    thought: str | None = None
    action: ToolCall | None = None
    observation: str | None = None


# =============================================================================
# Tool Registry
# =============================================================================

class ToolRegistry:
    """
    Manages the available tools for the agent.

    Each tool has:
    - a name (str)
    - a description (str) – critical for tool selection by the LLM
    - a JSON schema for the parameters (dict)
    - an implementation (callable)

    MLOps parallel: Comparable to a feature store registry or
    a service catalog – a central directory of capabilities
    that the agent can use at runtime.
    """

    def __init__(self):
        self._tools: dict[str, dict] = {}

    def register(self, name: str, description: str, parameters_schema: dict, func: callable):
        """Registers a new tool."""
        self._tools[name] = {
            "name": name,
            "description": description,
            "parameters": parameters_schema,
            "function": func,
        }

    def execute(self, tool_call: ToolCall) -> ToolResult:
        """Executes a tool and returns the result."""
        if tool_call.name not in self._tools:
            return ToolResult(
                tool_name=tool_call.name,
                result=None,
                success=False,
                error=f"Unbekanntes Tool: {tool_call.name}"
            )
        try:
            func = self._tools[tool_call.name]["function"]
            result = func(**tool_call.parameters)
            return ToolResult(tool_name=tool_call.name, result=result)
        except Exception as e:
            return ToolResult(
                tool_name=tool_call.name,
                result=None,
                success=False,
                error=str(e)
            )

    def get_tool_definitions(self) -> list[dict]:
        """
        Returns the tool definitions in the LLM API format.
        These are passed to the LLM so it knows which tools are available.
        """
        return [
            {
                "name": tool["name"],
                "description": tool["description"],
                "input_schema": tool["parameters"],
            }
            for tool in self._tools.values()
        ]


# =============================================================================
# Core component: ReAct loop (Reason + Act)
# =============================================================================

class ReActAgent:
    """
    ReAct loop: Alternates between reasoning and acting.

    This is one of the four core components of an agent – the loop
    that turns an LLM into an agent.

    The loop:
        1. THINK  – LLM analyzes the situation
        2. ACT    – LLM selects a tool and specifies parameters
        3. OBSERVE – Result of the tool call is shown to the LLM
        4. REPEAT  – Until the LLM gives a final answer (no tool call)

    Termination conditions:
        - LLM gives a text response (no tool call) -> done
        - Maximum step count reached -> guardrail kicks in

    Reference: Yao et al., "ReAct: Synergizing Reasoning and Acting
    in Language Models" (2022), https://arxiv.org/abs/2210.03629
    """

    def __init__(
        self,
        llm_client: Any,            # Anthropic() or OpenAI() client
        tool_registry: ToolRegistry,
        system_prompt: str = "",
        max_steps: int = 10,
    ):
        self.llm_client = llm_client
        self.tool_registry = tool_registry
        self.system_prompt = system_prompt
        self.max_steps = max_steps
        self.steps: list[AgentStep] = []

    def run(self, user_query: str) -> str:
        """
        Runs the ReAct loop.

        Pseudocode – becomes a runnable implementation in Block 1.2.
        """
        messages = [{"role": "user", "content": user_query}]

        for step_num in range(self.max_steps):
            step = AgentStep(step_number=step_num)

            # --- THINK + ACT ---
            # LLM call: The model sees the conversation so far
            # and decides whether to call a tool or respond.
            #
            # response = self.llm_client.messages.create(
            #     model="claude-sonnet-4-20250514",
            #     system=self.system_prompt,
            #     messages=messages,
            #     tools=self.tool_registry.get_tool_definitions(),
            # )
            response = None  # TODO: Implementation in Block 1.2

            # --- Decision: Tool call or final answer? ---
            #
            # if response.stop_reason == "end_turn":
            #     # LLM gave a text response -> done
            #     return self._extract_text(response)
            #
            # if response.stop_reason == "tool_use":
            #     # LLM wants to call a tool
            #     tool_call = self._extract_tool_call(response)
            #     step.action = tool_call
            #
            #     # --- OBSERVE ---
            #     result = self.tool_registry.execute(tool_call)
            #     step.observation = str(result.result)
            #
            #     # Feed result back into the conversation
            #     messages.append({"role": "assistant", "content": response.content})
            #     messages.append({
            #         "role": "user",
            #         "content": [{"type": "tool_result", ...}]
            #     })

            self.steps.append(step)

        # Guardrail: Maximum step count reached
        return "Maximale Schrittanzahl erreicht – Agent abgebrochen."


# =============================================================================
# Core component: Tool Use
# =============================================================================

class SingleTurnToolAgent:
    """
    Tool Use as a core component: A single LLM call with tool access.

    No loop – the LLM decides in a single pass whether it needs a tool,
    calls it if necessary, and responds.

    Strictly speaking, this is not an "agent" (no loop), but rather an
    "Augmented LLM" in Anthropic's terminology. However, Tool Use is
    an essential component – without tools the agent cannot interact
    with the outside world.

    Practical example: A chatbot that looks up order status when needed,
    but answers general questions directly.
    """

    def __init__(
        self,
        llm_client: Any,
        tool_registry: ToolRegistry,
        system_prompt: str = "",
    ):
        self.llm_client = llm_client
        self.tool_registry = tool_registry
        self.system_prompt = system_prompt

    def run(self, user_query: str) -> str:
        """
        Single LLM call with optional Tool Use.

        Flow:
            1. LLM receives query + tool definitions
            2. LLM decides: Do I need a tool? -> Yes/No
            3a. Yes: Tool call -> tool result -> LLM formulates answer
            3b. No: LLM responds directly
        """
        messages = [{"role": "user", "content": user_query}]

        # First LLM call
        # response = self.llm_client.messages.create(
        #     model="claude-sonnet-4-20250514",
        #     system=self.system_prompt,
        #     messages=messages,
        #     tools=self.tool_registry.get_tool_definitions(),
        # )

        # If tool call: execute and return result
        # if response.stop_reason == "tool_use":
        #     tool_call = self._extract_tool_call(response)
        #     result = self.tool_registry.execute(tool_call)
        #     messages.append({"role": "assistant", "content": response.content})
        #     messages.append({"role": "user", "content": [tool_result(result)]})
        #
        #     # Second LLM call with tool result
        #     response = self.llm_client.messages.create(...)
        #
        # return self._extract_text(response)

        return "TODO: Implementierung in Block 1.2"


# =============================================================================
# Architectural pattern: Explicit Planning
# =============================================================================

@dataclass
class Plan:
    """An LLM-generated plan with individual steps."""
    goal: str
    steps: list[str] = field(default_factory=list)
    current_step: int = 0
    completed: bool = False


class PlanningAgent:
    """
    Explicit Planning: Plan first, then execute.

    This is an optional architectural pattern – LLMs plan implicitly
    on every call, but here planning is implemented as an explicit,
    dedicated step with structured output.

    The flow:
        1. PLAN   – LLM breaks the task into sub-steps (Structured Output)
        2. EXECUTE – Each step is executed individually (with tools if needed)
        3. ADAPT   – After each step: review plan and adjust if necessary
        4. FINISH  – When all steps are completed -> result

    Variants:
        - Plan-and-Execute: Plan is created once, executed strictly
        - Adaptive Planning: Plan is re-evaluated after each step
        - Hierarchical Planning: Coarse plans -> detailed plans

    MLOps parallel: Comparable to a DAG in Airflow –
    a directed graph of work steps. The difference:
    With agents, the DAG is dynamically generated by the LLM.
    """

    def __init__(
        self,
        llm_client: Any,
        tool_registry: ToolRegistry,
        system_prompt: str = "",
        adaptive: bool = True,      # Re-evaluate plan after each step?
    ):
        self.llm_client = llm_client
        self.tool_registry = tool_registry
        self.system_prompt = system_prompt
        self.adaptive = adaptive
        self.plan: Plan | None = None

    def run(self, user_query: str) -> str:
        """
        Plans and executes.

        Phase 1 – Create plan:
            LLM receives the task and returns a structured plan.

        Phase 2 – Execute plan:
            Each step is given to the LLM as a mini-task.
            The LLM can use tools (ReAct for each step).

        Phase 3 (optional) – Adapt plan:
            After each step, the LLM checks whether the plan is still valid.
        """

        # --- Phase 1: Create plan ---
        # planning_prompt = f"""
        # Task: {user_query}
        #
        # Create a detailed plan with numbered steps.
        # Each step should be clear and actionable.
        # Return the plan as JSON: {{"steps": ["Step 1", ...]}}
        # """
        # plan_response = self.llm_client.messages.create(...)
        # self.plan = self._parse_plan(plan_response, goal=user_query)

        # --- Phase 2: Execute steps ---
        # results = []
        # for i, step in enumerate(self.plan.steps):
        #     step_prompt = f"""
        #     Overall task: {self.plan.goal}
        #     Current step ({i+1}/{len(self.plan.steps)}): {step}
        #     Previous results: {results}
        #     Execute this step.
        #     """
        #     step_result = self._execute_step(step_prompt)
        #     results.append(step_result)
        #
        #     # --- Phase 3: Adapt plan (optional) ---
        #     if self.adaptive:
        #         self.plan = self._maybe_revise_plan(self.plan, results)

        # --- Summarize final result ---
        # return self._summarize(self.plan.goal, results)

        return "TODO: Implementierung in Block 1.2"


# =============================================================================
# Architectural pattern: Reflection
# =============================================================================

@dataclass
class Evaluation:
    """Evaluation of an agent result through reflection."""
    is_satisfactory: bool
    feedback: str
    issues: list[str] = field(default_factory=list)
    score: float = 0.0   # 0.0 to 1.0


class ReflectionAgent:
    """
    Reflection: Generate, evaluate, improve.

    This is an optional architectural pattern – a dedicated evaluation
    of the final result as its own step. Not to be confused with
    the implicit micro-evaluation that the LLM performs on every loop
    iteration anyway ("Do I have enough information?").

    The flow:
        1. GENERATE  – LLM produces an initial result
        2. EVALUATE  – Evaluation of the result (see variants)
        3. IMPROVE   – If not good enough: LLM improves based on feedback
        4. REPEAT    – Until quality is sufficient or max iterations reached

    Variants:
        - Self-Reflection: The same LLM evaluates its own result
        - Second LLM: A separate model/prompt evaluates (Evaluator-Optimizer)
        - Deterministic: Automated tests or rule-based checks

    MLOps parallel: Feedback loop in the ML lifecycle –
    train model -> evaluate -> poor performance -> retrain.
    Or: Data Validation -> errors found -> re-processing.
    """

    def __init__(
        self,
        llm_client: Any,
        system_prompt: str = "",
        evaluation_prompt: str = "",
        max_iterations: int = 3,
        quality_threshold: float = 0.8,
    ):
        self.llm_client = llm_client
        self.system_prompt = system_prompt
        self.evaluation_prompt = evaluation_prompt
        self.max_iterations = max_iterations
        self.quality_threshold = quality_threshold
        self.iterations: list[tuple[str, Evaluation]] = []

    def run(self, user_query: str) -> str:
        """
        Generates, evaluates, and iteratively improves.
        """
        current_result = None

        for iteration in range(self.max_iterations):

            # --- GENERATE (or IMPROVE) ---
            if current_result is None:
                # First iteration: generate result
                # generate_prompt = f"Task: {user_query}"
                pass
            else:
                # Subsequent iterations: improve result based on feedback
                # improve_prompt = f"""
                # Task: {user_query}
                # Your previous result: {current_result}
                # Feedback: {evaluation.feedback}
                # Issues: {evaluation.issues}
                # Please improve the result.
                # """
                pass

            # current_result = self._call_llm(prompt)

            # --- EVALUATE ---
            # evaluation = self._evaluate(user_query, current_result)
            # self.iterations.append((current_result, evaluation))
            #
            # if evaluation.is_satisfactory:
            #     return current_result
            #
            # # Evaluation failed -> next iteration

            pass

        # Max iterations reached – return best result
        # return self._best_result()

        return "TODO: Implementierung in Block 1.2"

    def _evaluate(self, task: str, result: str) -> Evaluation:
        """
        Evaluates a result.

        In practice, this can be:
        - LLM-based: A second LLM call with an evaluation prompt
        - Test-based: Automated tests (e.g., for code)
        - Rule-based: Checks against predefined criteria
        - Hybrid: Combination of all approaches
        """
        # eval_prompt = f"""
        # Task: {task}
        # Result: {result}
        #
        # Evaluate this result:
        # 1. Is it correct?
        # 2. Is it complete?
        # 3. What is missing or wrong?
        # Return a JSON: {{"score": 0.0-1.0, "issues": [...], "feedback": "..."}}
        # """
        # return self._parse_evaluation(self._call_llm(eval_prompt))

        return Evaluation(is_satisfactory=True, feedback="TODO", score=0.0)


# =============================================================================
# Overview: Core components and architectural patterns
# =============================================================================

COMPONENT_OVERVIEW = """
Kernkomponenten (essentiell – ohne diese ist es kein Agent):
┌──────────────┬───────────────────┬───────────────────┬──────────────────┐
│ Komponente   │ Kernidee          │ Rolle              │ Typische Kosten  │
├──────────────┼───────────────────┼───────────────────┼──────────────────┤
│ ReAct-Loop   │ Think-Act-Observe │ Der Loop macht das │ Mittel (Loop)    │
│              │ Loop              │ LLM zum Agenten    │                  │
├──────────────┼───────────────────┼───────────────────┼──────────────────┤
│ Tool Use     │ LLM ruft externe  │ Interaktion mit    │ Niedrig (1-2     │
│              │ Funktionen auf    │ der Aussenwelt     │ LLM-Calls)       │
└──────────────┴───────────────────┴───────────────────┴──────────────────┘

Architekturmuster (optional – erweitern die Fähigkeiten):
┌──────────────┬───────────────────┬───────────────────┬──────────────────┐
│ Muster       │ Kernidee          │ Wann einsetzen     │ Typische Kosten  │
├──────────────┼───────────────────┼───────────────────┼──────────────────┤
│ Explizites   │ Dedizierter Plan- │ Komplexe Aufgaben  │ Hoch (Plan +     │
│ Planning     │ Schritt mit       │ mit Teilschritten  │ Ausführung)      │
│              │ Structured Output │                    │                  │
├──────────────┼───────────────────┼───────────────────┼──────────────────┤
│ Reflection   │ Dedizierte        │ Qualitätskritische │ Hoch (mehrere    │
│              │ Bewertung des     │ Aufgaben           │ Iterationen)     │
│              │ finalen Ergebnis  │                    │                  │
└──────────────┴───────────────────┴───────────────────┴──────────────────┘

Nicht dargestellt: LLM und State (weitere Kernkomponenten) sowie
System Prompt (essentielle Konfiguration). Siehe README.md.
"""


if __name__ == "__main__":
    print("=== Kernkomponenten und Architekturmuster eines AI-Agenten ===")
    print(COMPONENT_OVERVIEW)
    print()
    print("Dieses Modul enthält Skelett-Implementierungen.")
    print("Lauffähige Versionen folgen in Block 1.2 (ReAct-Agent von Grund auf).")
    print()
    print("Kernkomponenten:")
    print("  - ReActAgent:          Reason + Act Loop (essentiell)")
    print("  - SingleTurnToolAgent: Tool Use ohne Loop (Augmented LLM)")
    print()
    print("Architekturmuster:")
    print("  - PlanningAgent:       Expliziter Plan → Execute → Adapt")
    print("  - ReflectionAgent:     Generate → Evaluate → Improve")
