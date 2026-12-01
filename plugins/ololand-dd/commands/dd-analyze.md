---
description: Run the deal's bounded due-diligence extraction pipeline — financial snapshot, five-dimension risk extraction, and target-only commercial findings. Valuation, forensic QoE, conflict detection, war-game, and memo generation are separate explicit actions.
---

# Due Diligence Analysis

Run the bounded extraction and risk-analysis pipeline on a deal using OloLand's institutional control system. This command does not run DCF/LBO/Monte Carlo, war-game, forensic QoE, cross-document conflict detection, or memo generation.

## Usage

```
/dd-analyze <deal_id>
```

## Arguments

- `deal_id` (required) — The deal ID to analyze. The backend tool does not accept a narrower scope parameter.

## Execution

1. Verify the deal exists using the `get_deal` MCP tool.
2. **Status-only questions are a terminal read-only path and never start a run.** If the user is asking whether an earlier run finished or what it produced, do not continue to step 3 and do not call `run_due_diligence`. Call `get_analysis_run_status(deal_id, analysis_run_id)` with the `analysis_run_id` an earlier `run_due_diligence` call returned, report its `status`, `current_stage` and per-step states, and stop. If the caller has no `analysis_run_id`, say the run cannot be identified; do not read the latest run instead, because without an id that tool returns the latest Full Analysis, which is a different run. Do not use `check_task_status` for this: it reports only the parent task's state, not the run's steps.
3. Call `run_due_diligence(deal_id)` exactly once. It starts a canonical extraction run (`run_kind` `master_extraction`) and returns its `analysis_run_id`. Its bounded contract is:
   - Simplified financial statement extraction into the deal snapshot
   - Risk extraction across the five dimensions: HR, Legal, Tech, Commercial, and Financial
   - Target-only commercial opportunities, insights, and synergies extraction
   - No DCF, LBO, Monte Carlo, war-game, forensic QoE, conflict detector, memo, or other valuation engine

   If it returns `status: "already_running"`, no new run started: follow the returned `analysis_run_id` instead.
4. Poll `get_analysis_run_status(deal_id, analysis_run_id)` every ~10 seconds until `status` is `completed`, `partial` or `failed`, for at most ~10 minutes. If it is still running when that budget runs out, stop polling, report the steps finished so far, and give the user the `analysis_run_id` to check later.
5. After the run ends, read `get_financial_snapshot` and `get_deal_risks`:
   - Treat the financial leg as fresh only when the snapshot's `created_at` is at or after the run's `started_at`. Otherwise report it as pending or stale.
   - `get_deal_risks` returns the latest available register, which may include rows from earlier runs. Label them **latest available risks**, not "risks extracted by this run".
   - Report each extraction step's state from `steps`. A step that did not complete is pending or failed, not done.
   - `get_deal_summary_tiles` may be read separately when useful, but do not claim this run created or refreshed those tiles.
6. Call the run complete only when `status` is `completed`. For `partial` or `failed`, name the steps that did not complete, and pass on `warnings` and `error_summary` as returned.

## After Completion

Report:
- Run status (`completed`, `partial`, `failed`, or still running) with the `analysis_run_id`, and the state of each extraction step
- Count and severity mix of the latest risk rows returned within `get_deal_risks`' tool limit, explicitly not a total-register count and not attributed to this run
- Top 5 latest available risks with evidence citations
- Financial snapshot (revenue, EBITDA, margins) only when its `created_at` proves post-request freshness; otherwise state pending/stale
- Any source or coverage gaps returned by the extraction tools
- Explicitly note that conflict detection, forensic QoE, valuation, and memo generation were not run
- Suggested next steps: `/valuation <deal_id> read all` to inspect governed models and source-backed market evidence, or `/valuation <deal_id> run all` only when the user explicitly asks to create fresh model candidates; `/risk-report <deal_id>` for deep risk analysis

## Output URL Conventions (STRICT)

When linking to OloLand web app pages in your output, use ONLY these canonical patterns. The domain is **`app.ololand.ai`** — never `.com`. Path segments are exact (e.g. `dataroom` not `data-room`; `due-diligence` with hyphen).

- Risks view: `https://app.ololand.ai/deals/{deal_id}/risks`
- Data room: `https://app.ololand.ai/deals/{deal_id}/dataroom`
- Valuations: `https://app.ololand.ai/deals/{deal_id}/valuations`
- Deal summary: `https://app.ololand.ai/deals/{deal_id}/summary`
- Due diligence: `https://app.ololand.ai/deals/{deal_id}/due-diligence`

If a tool response gives you a `view_url`, render that verbatim. Never construct a URL the tool didn't return when the tool gave you one.
