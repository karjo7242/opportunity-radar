# Opportunity Radar — platform foundation

This branch adds a single-operator web control centre around the existing discovery engine.

## What it automates
1. The existing GitHub, Reddit, Remote OK and We Work Remotely collectors discover public listings.
2. The existing classifier filters obvious risk signals and prepares a Dari summary and analysis.
3. The API imports discovered records into SQLite.
4. The dashboard searches and sorts opportunities.
5. A work brief, rough effort band, starter README and acceptance checklist can be generated.
6. Work-item details can be retrieved through the authenticated API, and generated text artifacts can be downloaded as a ZIP from the dashboard.
7. QA state and human approval are tracked.

## Human checkpoint
Approval is an internal review status only. The platform does not create accounts, contact clients, submit proposals, make purchases, process payments, or publish deliverables. Country and age eligibility must be checked against the original platform rules by a trusted adult. UNKNOWN is not permission.

## Run locally
```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-platform.txt
export RADAR_ADMIN_TOKEN='replace-with-a-long-random-secret'
uvicorn app.platform:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000. The dashboard asks for the admin token. Do not expose this service publicly without HTTPS, a secure secret, and a production authentication review.

## Main API routes

All routes except health and the dashboard require an Authorization header:
Authorization: Bearer YOUR_RADAR_ADMIN_TOKEN

| Method | Route | Purpose |
| --- | --- | --- |
| GET | /api/health | Service and discovery status |
| GET | /api/summary | Dashboard counters |
| GET | /api/opportunities | Search; supports limit and offset |
| POST | /api/hunt | Start a discovery run |
| POST | /api/opportunities/{id}/prepare | Create a review-only work item |
| GET | /api/work | List work items |
| GET | /api/work/{id} | Read a work item and its artifacts |
| GET | /api/work/{id}/artifacts.zip | Download its text artifacts |
| POST | /api/work/{id}/approval | Record an internal review decision |
| POST | /api/work | Create a manual work item |

Approval never triggers an external application, message, payment, or publication.

## Container
```bash
docker build -t opportunity-radar .
docker run --rm -p 8000:8000 -e RADAR_ADMIN_TOKEN='replace-me' -v radar-data:/srv/radar/data opportunity-radar
```

## Current limitations
- SQLite is suitable for a personal pilot; PostgreSQL and a worker queue are needed for multi-worker/high-volume deployment.
- The current hunter engine caps each run and retains a bounded feed. This is not million-scale infrastructure.
- Estimates are heuristic and low-confidence until task requirements are confirmed.
- Artifact generation is a starter brief and checklist, not a finished client deliverable. ZIP export packages only these reviewable text artifacts.
- Configure and test a trusted LLM endpoint separately; never commit API keys.
