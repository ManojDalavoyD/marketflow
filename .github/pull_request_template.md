## Jira Ticket
- **Ticket:** `MF-`
- **Sprint:** 

## Summary of Changes
- 

## Automated Verification
- [ ] `ruff check app tests scripts` passed
- [ ] `pytest --cov=app.pipeline --cov=app.services.rules_service --cov-fail-under=80` passed (`Coverage: ___%`)
- [ ] `npm run build` (`tsc -b && vite build`) passed
- [ ] Docker images built cleanly (`backend` & `frontend`)

## LBG Engineering Checklist
- [ ] Feature branch created off `dev`
- [ ] RBAC (`deps.py`), partner isolation, and PII masking (`pii.py`) preserved
- [ ] No hardcoded secrets or manual AWS console drift
- [ ] `docs/AI_PROMPT_LOG.md` updated if core logic changed
