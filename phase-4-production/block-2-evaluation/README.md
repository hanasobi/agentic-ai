# Block 4.2: Evaluation & Testing

## What Is This?

An evaluation pipeline for the handoff agent from Phase 3 with:
- **20 test cases** (10 base from Phase 3 + 10 harder edge cases)
- **LLM-as-Judge** quality scoring (1-5)
- **Regression testing** with stored baseline
- **Auto-generated Markdown report**

## Core Concepts

### Evaluation Levels

| Level | Metric | Type |
|-------|--------|------|
| Task Success | Correct error category | rule-based |
| Tool Selection | Runbook keyword in report | rule-based |
| Response Quality | LLM-as-Judge score (1-5) | non-deterministic |
| Efficiency | LLM calls, steps | rule-based |

### Regression Testing

```
First run:     python main.py --save-baseline
               → saves baseline/baseline.json

Follow-up runs: python main.py
               → compares with baseline
               → reports regressions (score dropped >= 1 point)
```

### Test Set Structure

```
Base (Phase 3):     oom_01..05, timeout_01..05   — simple, clear incidents
Extended (new):     oom_06..10, timeout_06..10   — harder edge cases:
                      - Java OutOfMemoryError
                      - Node-level MemoryPressure
                      - Sidecar container OOM
                      - Early warning (no OOMKill, but trend)
                      - Init container crash
                      - Redis connection timeout
                      - gRPC DEADLINE_EXCEEDED
                      - DNS timeout
                      - External API timeout
                      - Connection pool exhausted
```

## Setup

```bash
# .env from Phase 3 or create new (ANTHROPIC_API_KEY)
cp ../../phase-3-multi-agent/block-2-handoff-evaluation/.env .env

# Install dependencies
pip install -r requirements.txt
```

## Execution

```bash
# First run — create baseline
python main.py --save-baseline

# Follow-up runs — regression check
python main.py

# Base test cases only (10 instead of 20, for a quick check)
python main.py --no-extended

# Open report
open reports/eval-report-*.md
```

## File Structure

```
block-2-evaluation/
  evaluation/
    test_cases.py    # 20 test cases (imports Phase 3 + 10 new)
    evaluator.py     # Eval logic + LLM-as-Judge
    report.py        # Markdown report + baseline management
  baseline/
    baseline.json    # stored baseline (after --save-baseline)
  reports/
    eval-report-*.md # auto-generated reports (one per run)
  main.py
  requirements.txt
```

## Lesson Learned

**LLM-as-Judge is not suitable as a CI/CD gate.** The score is
non-deterministic -- the same output can score 4/5 today and 3/5
tomorrow. Only rule-based metrics (`correct_category`, runbook keywords)
are suitable as hard gates. LLM-as-Judge is a soft metric for
observation, not a decision criterion.

**Eval versioning is the hardest problem.** A baseline is only
comparable if the judge model, prompt hash, test set hash, and
agent commit SHA are identical. If the judge model changes (new release),
old scores are no longer comparable. Without this tracking,
regression testing is not trustworthy. Tools like LangSmith (datasets,
experiments) provide support here -- similar to MLflow for traditional
ML experiments.

**Test set creation is easier, evaluation is harder.** Instead of
thousands of labeled examples, 20 hand-written test cases with
`expected_category` and `expected_runbook_keyword` suffice. But not all aspects
are deterministically measurable -- report quality, tone, and completeness
require LLM-as-Judge or human evaluation, both with their own
reliability issues.

## CI/CD Note

For a CI/CD pipeline:
1. Check the baseline into the repository (`baseline/baseline.json`)
2. On every PR: run `python main.py`
3. Only use rule-based metrics as hard gates (no LLM judge score)
4. Save the report as a CI artifact
