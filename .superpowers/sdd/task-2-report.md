Status: DONE
Commits:
- `e19b1f6 feat(api): agent schedule prefs and cron run-due endpoint`
Tests:
- `uv run --with-requirements services/api/requirements.txt pytest services/api/tests/test_agent_schedules.py -v`
- `uv run --with-requirements services/api/requirements.txt python -m py_compile services/api/agent_schedule.py services/api/models.py services/api/engagements_router.py services/api/agents_router.py services/api/tests/test_agent_schedules.py`
Concerns:
- `pgvector` extension unavailable locally; `cursor_code_db` sync done without embeddings/index rebuild.
Report path: `.superpowers/sdd/task-2-report.md`
Recent update:
- Status: FIXED
- Commit: `e86ac1f fix(api): normalize agent_schedule imports`
- Tests: `uv run --with-requirements services/api/requirements.txt pytest services/api/tests/test_agent_schedules.py -q` -> `9 passed, 1 warning`
