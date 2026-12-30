"""Single-operator Opportunity Radar platform API.
Automation can discover, classify, estimate, draft and QA internal artifacts.
Human approval is required before any external communication or consequential action.
This application deliberately does not submit applications, contact clients, or process payments.
"""
from __future__ import annotations

import hashlib
import io
import hmac
import json
import os
import sqlite3
import threading
import time
import zipfile
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DB_PATH = Path(os.getenv("RADAR_DB_PATH", str(DATA / "radar.sqlite3")))
TOKEN = os.getenv("RADAR_ADMIN_TOKEN", "")
DATA.mkdir(exist_ok=True)

app = FastAPI(title="Opportunity Radar", version="1.0.0",
              description="Discover, evaluate, prepare and review opportunities.")
app.mount("/static", StaticFiles(directory=str(ROOT / "app" / "static")), name="static")
_lock = threading.Lock()
_hunt_state = {"running": False, "last_started": None, "last_finished": None, "error": None}


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    return db


def init_db() -> None:
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS opportunities (
          id TEXT PRIMARY KEY, url TEXT NOT NULL UNIQUE, source TEXT NOT NULL DEFAULT '',
          title TEXT NOT NULL, category TEXT NOT NULL DEFAULT 'other', score REAL NOT NULL DEFAULT 0,
          country_status TEXT NOT NULL DEFAULT 'UNKNOWN', summary TEXT NOT NULL DEFAULT '',
          analysis_json TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'new',
          created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS work_items (
          id TEXT PRIMARY KEY, opportunity_id TEXT NOT NULL REFERENCES opportunities(id),
          title TEXT NOT NULL, brief TEXT NOT NULL, estimate_json TEXT NOT NULL DEFAULT '{}',
          artifacts_json TEXT NOT NULL DEFAULT '{}', qa_json TEXT NOT NULL DEFAULT '{}',
          approval_status TEXT NOT NULL DEFAULT 'pending', created_at INTEGER NOT NULL,
          updated_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_opportunities_score ON opportunities(score DESC);
        CREATE INDEX IF NOT EXISTS idx_opportunities_status ON opportunities(status);
        CREATE INDEX IF NOT EXISTS idx_work_approval ON work_items(approval_status);
        """)
init_db()


def require_admin(authorization: str | None = Header(default=None)) -> None:
    # Fail closed when no token is configured: do not expose personal work data.
    if not TOKEN:
        raise HTTPException(503, "Set RADAR_ADMIN_TOKEN before using the API.")
    supplied = authorization.removeprefix("Bearer ").strip() if authorization else ""
    if not supplied or not hmac.compare_digest(supplied, TOKEN):
        raise HTTPException(401, "Invalid admin token.")


class ApprovalInput(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    note: str = Field(default="", max_length=2000)


class WorkInput(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    brief: str = Field(min_length=10, max_length=12000)


def row_dict(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    for key in ("analysis_json", "estimate_json", "artifacts_json", "qa_json"):
        if key in item:
            try: item[key.removesuffix("_json")] = json.loads(item.pop(key))
            except ValueError: item[key.removesuffix("_json")] = {}
    return item


def import_hunts() -> int:
    source = ROOT / "docs" / "data" / "hunts.json"
    if not source.exists(): return 0
    try: items = json.loads(source.read_text(encoding="utf-8")).get("hunts", [])
    except (OSError, ValueError): return 0
    now, count = int(time.time()), 0
    with connect() as db:
        for item in items:
            url = str(item.get("url", "")).strip()
            if not url.startswith(("https://", "http://")): continue
            uid = str(item.get("id") or hashlib.sha1(url.encode()).hexdigest()[:12])
            analysis = {k: item.get(k) for k in ("need_fa", "plan_fa", "deliverables_fa",
                "questions_fa", "risk_fa", "can_prepare", "proposal_draft", "files")}
            cur = db.execute("""INSERT OR IGNORE INTO opportunities
              (id,url,source,title,category,score,country_status,summary,analysis_json,created_at,updated_at)
              VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
              (uid,url,str(item.get("source","")),str(item.get("title","بدون عنوان")),
               str(item.get("category","other")),float(item.get("score",0)),
               str(item.get("country_status","UNKNOWN")),str(item.get("summary","")),
               json.dumps(analysis,ensure_ascii=False),now,now))
            count += cur.rowcount
    return count


def estimate(title: str, brief: str) -> dict[str, Any]:
    # Transparent heuristic estimate, not a promise or price quote.
    words = len(brief.split())
    complexity = min(5, max(1, 1 + words // 180))
    return {"complexity": complexity, "effort_band": ["", "1-3 hours", "half day",
            "1-2 days", "3-5 days", "1-2 weeks"][complexity],
            "confidence": "low", "basis": "Rough text-complexity heuristic; refine after requirements review.",
            "unknowns": ["scope", "deadline", "acceptance criteria", "required tools"]}


def make_work(opportunity: dict[str, Any]) -> dict[str, Any]:
    brief = "\n".join([opportunity.get("summary",""),
        str(opportunity.get("analysis",{}).get("need_fa","")),
        str(opportunity.get("analysis",{}).get("plan_fa","")),
        str(opportunity.get("analysis",{}).get("deliverables_fa",""))]).strip()
    artifacts = {
        "README.md": "# Work draft\\n\\nThis is a review-only project brief.\\n\\n" + brief,
        "acceptance-checklist.md": "# Acceptance checklist\\n\\n- [ ] Requirements confirmed\\n- [ ] Scope and deadline confirmed\\n- [ ] Deliverable reviewed\\n- [ ] Quality checks passed",
    }
    supplied = opportunity.get("analysis", {}).get("files", {})
    if isinstance(supplied, dict):
        for raw_name, content in list(supplied.items())[:30]:
            if not isinstance(raw_name, str) or not isinstance(content, str):
                continue
            name = Path(raw_name).name
            if name and name not in (".", "..") and len(content) <= 200_000:
                artifacts[name] = content
    return {"brief": brief or "ابتدا متن آگهی و نیازمندی‌های آن به‌صورت دستی بررسی شود.",
            "estimate": estimate(opportunity["title"], brief),
            "artifacts": artifacts,
            "qa": {"status": "needs_review", "checks": [
                {"name":"brief_present","passed":bool(brief)},
                {"name":"scope_confirmed","passed":False},
                {"name":"acceptance_criteria_confirmed","passed":False}],
                "note":"AI-generated starter files are unverified drafts; no deliverable is complete until a human verifies it."}}


def artifact_zip(artifacts: dict[str, Any]) -> bytes:
    """Build a safe in-memory ZIP from generated text artifacts."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for raw_name, raw_content in artifacts.items():
            name = Path(str(raw_name)).name
            if not name or name in (".", ".."):
                continue
            archive.writestr(name, str(raw_content))
    return buffer.getvalue()


def run_hunt() -> None:
    with _lock:
        if _hunt_state["running"]: return
        _hunt_state.update(running=True,last_started=int(time.time()),error=None)
    try:
        import hunter_engine
        hunter_engine.main()
        import_hunts()
    except Exception as exc:
        _hunt_state["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    finally:
        _hunt_state.update(running=False,last_finished=int(time.time()))


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    return (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "service": "opportunity-radar", "version": app.version,
            "hunt": dict(_hunt_state)}


@app.get("/api/summary", dependencies=[Depends(require_admin)])
def summary() -> dict[str, Any]:
    with connect() as db:
        return {"opportunities": db.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0],
                "high_score": db.execute("SELECT COUNT(*) FROM opportunities WHERE score>=8").fetchone()[0],
                "pending_approvals": db.execute("SELECT COUNT(*) FROM work_items WHERE approval_status='pending'").fetchone()[0],
                "work_items": db.execute("SELECT COUNT(*) FROM work_items").fetchone()[0]}


@app.get("/api/opportunities", dependencies=[Depends(require_admin)])
def opportunities(q: str = "", category: str = "", status: str = "",
                  limit: int = Query(100, ge=1, le=500),
                  offset: int = Query(0, ge=0, le=1000000)) -> list[dict[str, Any]]:
    clauses, args = [], []
    if q: clauses.append("(title LIKE ? OR summary LIKE ?)"); args += [f"%{q}%",f"%{q}%"]
    if category: clauses.append("category=?"); args.append(category)
    if status: clauses.append("status=?"); args.append(status)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with connect() as db:
        rows = db.execute("SELECT * FROM opportunities"+where+" ORDER BY score DESC,created_at DESC LIMIT ? OFFSET ?",(*args,limit,offset)).fetchall()
    return [row_dict(r) for r in rows]


@app.post("/api/hunt", dependencies=[Depends(require_admin)])
def hunt() -> dict[str, Any]:
    if _hunt_state["running"]: return {"accepted":False,"message":"Hunt already running."}
    threading.Thread(target=run_hunt,daemon=True).start()
    return {"accepted":True,"message":"Discovery started in background."}


@app.post("/api/opportunities/{opportunity_id}/prepare", dependencies=[Depends(require_admin)])
def prepare(opportunity_id: str) -> dict[str, Any]:
    with connect() as db:
        row = db.execute("SELECT * FROM opportunities WHERE id=?",(opportunity_id,)).fetchone()
        if not row: raise HTTPException(404,"Opportunity not found.")
        opportunity = row_dict(row)
        existing = db.execute("SELECT id FROM work_items WHERE opportunity_id=?",(opportunity_id,)).fetchone()
        if existing: return {"work_id":existing["id"],"created":False}
        draft = make_work(opportunity)
        wid, now = hashlib.sha1((opportunity_id+str(time.time())).encode()).hexdigest()[:16], int(time.time())
        db.execute("""INSERT INTO work_items(id,opportunity_id,title,brief,estimate_json,artifacts_json,qa_json,created_at,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?)""",(wid,opportunity_id,opportunity["title"],draft["brief"],
          json.dumps(draft["estimate"],ensure_ascii=False),json.dumps(draft["artifacts"],ensure_ascii=False),
          json.dumps(draft["qa"],ensure_ascii=False),now,now))
    return {"work_id":wid,"created":True,"approval_status":"pending","message":"Draft and checklist prepared; human review required."}


@app.get("/api/work", dependencies=[Depends(require_admin)])
def work_items(approval_status: str = "") -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute("SELECT * FROM work_items WHERE (?='' OR approval_status=?) ORDER BY created_at DESC",
                          (approval_status,approval_status)).fetchall()
    return [row_dict(r) for r in rows]


@app.get("/api/work/{work_id}", dependencies=[Depends(require_admin)])
def work_detail(work_id: str) -> dict[str, Any]:
    with connect() as db:
        row = db.execute("SELECT * FROM work_items WHERE id=?", (work_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Work item not found.")
    return row_dict(row)


@app.get("/api/work/{work_id}/artifacts.zip", dependencies=[Depends(require_admin)])
def download_artifacts(work_id: str) -> StreamingResponse:
    with connect() as db:
        row = db.execute("SELECT artifacts_json FROM work_items WHERE id=?", (work_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Work item not found.")
    try:
        artifacts = json.loads(row["artifacts_json"])
    except (TypeError, ValueError):
        artifacts = {}
    if not isinstance(artifacts, dict) or not artifacts:
        raise HTTPException(404, "No artifacts available.")
    payload = artifact_zip(artifacts)
    return StreamingResponse(io.BytesIO(payload), media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="radar-work-{work_id}.zip"'})


@app.post("/api/work/{work_id}/approval", dependencies=[Depends(require_admin)])
def approval(work_id: str, payload: ApprovalInput) -> dict[str, Any]:
    with connect() as db:
        row = db.execute("SELECT id FROM work_items WHERE id=?",(work_id,)).fetchone()
        if not row: raise HTTPException(404,"Work item not found.")
        # Approval only changes the internal review state. It never sends, applies, pays or publishes.
        state = "approved_for_internal_use" if payload.decision=="approve" else "rejected"
        db.execute("UPDATE work_items SET approval_status=?,updated_at=? WHERE id=?",
                   (state,int(time.time()),work_id))
    return {"work_id":work_id,"approval_status":state,
            "note":"Internal review state updated; no external action was taken."}


@app.post("/api/work", dependencies=[Depends(require_admin)])
def create_work(payload: WorkInput) -> dict[str, Any]:
    draft = make_work({"title":payload.title,"summary":payload.brief,"analysis":{}})
    wid, now = hashlib.sha1((payload.title+str(time.time())).encode()).hexdigest()[:16],int(time.time())
    with connect() as db:
        oid = "manual-" + wid
        db.execute("""INSERT INTO opportunities
          (id,url,source,title,category,score,country_status,summary,analysis_json,created_at,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(oid,"local://"+oid,"manual",payload.title,"manual",0,
          "UNKNOWN",payload.brief,"{}",now,now))
        db.execute("""INSERT INTO work_items(id,opportunity_id,title,brief,estimate_json,artifacts_json,qa_json,created_at,updated_at)
          VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)""",(wid,oid,payload.title,payload.brief,
          json.dumps(draft["estimate"]),json.dumps(draft["artifacts"]),json.dumps(draft["qa"]),now,now))
    return {"work_id":wid,"approval_status":"pending"}


@app.on_event("startup")
def startup() -> None:
    import_hunts()
