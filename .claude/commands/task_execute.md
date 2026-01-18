---
description: Execute a plan from .task/specs/ with coordinated agent orchestration
---

# Execute Plan: $ARGUMENTS

Execute the specified plan through coordinated agent orchestration with batched execution and feedback pauses.

## Step 1: Load Plan

**If $ARGUMENTS is empty:**
- List available plans in `.task/specs/`
- Use AskUserQuestion to let user select

**If $ARGUMENTS contains `/` or ends with `.md`:**
- Treat as file path, read directly

**Otherwise:**
- Look for `.task/specs/$ARGUMENTS.md`

Read the plan file now.

## Step 2: Validate Structure

Parse tasks from the plan using flexible extraction:
- Checkboxes: `- [ ] Task description`
- Numbered lists: `1. Task description`
- Sections: `## Backend`, `## Frontend`, etc.
- Acceptance Criteria items

**If structure is non-standard** (no clear tasks found):
1. Show warning to user
2. Ask: "Convert via /task_plan or continue as-is?"
3. If convert — invoke /task_plan with current file

## Step 3: Pre-execution Checks

1. **File validation:**
   - Check if files mentioned in plan exist
   - Show warnings for missing files (don't block)

2. **Quick test check:**
   - Identify affected modules from plan
   - Run: `pytest tests/test_{module}.py -x --tb=short -q`
   - Show warning if tests fail (don't block)

## Step 4: Create TodoWrite

Create todos for all extracted tasks:
```
TodoWrite([
  { content: "Task 1", status: "pending", activeForm: "Working on Task 1" },
  { content: "Task 2", status: "pending", activeForm: "Working on Task 2" },
  ...
])
```

## Step 5: Execute in Batches

**Batch size: 3 tasks**

For each batch:

### 5.1 Determine Agent Mapping

Map each task to an agent from `.claude/agents/`:

| Pattern in task | Agent |
|-----------------|-------|
| models.py, SQLAlchemy, schema, migration | migration-agent |
| test_, pytest, fixture, coverage | test-writer |
| security, OWASP, injection, auth | security-agent |
| Docker, compose, Dockerfile | infra-agent |
| refactor, cleanup, duplicate, DRY | refactor-agent |
| validate, verify, check AC | validator |
| frontend, vue, component, view | code-implementor |
| backend, API, endpoint, router | code-implementor |

### 5.2 Determine Parallelism

Analyze tasks in batch:
- If tasks touch different files/modules → can parallelize
- Backend and frontend tasks → can parallelize
- Same file touched by multiple tasks → sequential

### 5.3 Execute Tasks

For each task:
1. Mark as `in_progress` in TodoWrite
2. Launch appropriate agent via Task tool
3. Wait for completion
4. Read agent's JSON report from `.task/reports/`
5. Mark as `completed` in TodoWrite

**On error (status='partial' or 'error'):**
1. Analyze error from agent report
2. Smart retry once:
   - Test failure → try code-implementor to fix cause
   - Import error → same agent with error context
   - Unknown → ask user
3. If still fails → continue other tasks, accumulate error

### 5.4 Process Next Steps

From agent reports, handle `next_steps`:
- **Auto-execute trivial:** lint fix, format, update import
- **Accumulate for summary:** larger refactors, API changes

### 5.5 Pause for Feedback

After batch, show compact progress:
```
Batch N/M completed (X/Y tasks)
✅ Backend: N tasks
✅ Frontend: N tasks
⚠️ Warnings: N

Ready for feedback.
```

Use AskUserQuestion with options:
- "Continue" — next batch
- "Edit plan" — modify remaining tasks
- "Skip task" — skip specific task
- "Stop" — halt execution
- "Show details" — verbose progress

## Step 6: Auto-actions

### 6.1 Auto-migration

If any task changed `app/db/models.py`:
- Launch migration-agent
- Create alembic revision (don't apply)

### 6.2 Auto-validation

After ALL tasks complete:
- Launch validator agent
- Check Acceptance Criteria from plan
- Include verdict in final report

## Step 7: Generate Report

Save consolidated report to `.task/reports/execution-{plan-name}-{timestamp}.json`:

```json
{
  "execution": {
    "plan": "{plan-name}",
    "plan_path": "{path}",
    "started_at": "ISO timestamp",
    "completed_at": "ISO timestamp",
    "status": "success|partial|failed"
  },
  "tasks": [...],
  "summary": {
    "total_tasks": N,
    "completed": N,
    "failed": N,
    "skipped": N,
    "warnings": N
  },
  "validation": {...},
  "git_changes": {...},
  "next_steps": [...]
}
```

## Step 8: Final Output

Show grouped summary:
```
═══════════════════════════════════════════════════════════
  EXECUTION COMPLETE: {plan-name}
═══════════════════════════════════════════════════════════

✅ Backend (N tasks)
   • Task 1 description
   • Task 2 description

✅ Frontend (N tasks)
   • Task 1 description

⚠️ Warnings (N)
   • Warning 1
   • Warning 2

📊 Validation: {VERDICT}
   ✅ N criteria passed
   ⚠️ N criteria partial

📁 Changes: +N -N in N files
```

## Step 9: Propose Commit

1. Run `git diff --stat` to show changes
2. Generate commit message based on completed tasks
3. Ask user: "Commit changes? [yes/no/show diff]"
4. If yes — create commit with message
5. **NEVER commit automatically without confirmation**

Commit message format:
```
feat({scope}): {summary}

- Detail 1
- Detail 2

```

---

## Important Rules

1. **Always use TodoWrite** to track progress
2. **Always pause between batches** for feedback
3. **Never skip validation** at the end
4. **Never commit without user confirmation**
5. **Retry errors only once** with smart agent selection
6. **Supervisor merges conflicts** when parallel agents touch same file
