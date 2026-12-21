from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from nolog.pipeline import analyze_logs, load_settings
from nolog.report import format_markdown_report
from nolog.store import (
    find_similar_incidents,
    get_incident,
    get_new_templates,
    init_db,
    list_incidents,
    save_feedback,
    save_incident,
)

CONFIG_DIR = Path("config")
RULES_DIR = Path("rules")
WEB_DIR = Path(__file__).parent / "web"


class TriageRequest(BaseModel):
    logs: str


class FeedbackRequest(BaseModel):
    correct_root: str
    correct_fault: str
    note: str = ""


def create_app(
    config_dir: Path = CONFIG_DIR,
    rules_dir: Path = RULES_DIR,
    db_path: Path | None = None,
) -> FastAPI:
    settings = load_settings(config_dir / "settings.yaml")
    max_bytes = int(settings.get("api", {}).get("max_request_bytes", 1048576))
    resolved_db = db_path or Path(settings.get("storage", {}).get("db_path", "nolog.db"))
    init_db(resolved_db)

    app = FastAPI(title="nolog")

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        body = await request.body()
        if len(body) > max_bytes:
            raise HTTPException(status_code=413, detail="Request too large")
        return await call_next(request)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/triage")
    def triage(req: TriageRequest):
        result = analyze_logs(req.logs, config_dir=config_dir, rules_dir=rules_dir)
        msgs = [l["msg"] for l in result.get("lines", []) if not l.get("is_unknown")]
        result["new_templates"] = get_new_templates(resolved_db, msgs)
        incident_id = save_incident(resolved_db, result)
        result["id"] = incident_id
        result["similar_incidents"] = find_similar_incidents(resolved_db, msgs, exclude_id=incident_id)
        return result

    @app.get("/incidents")
    def incidents():
        return {"items": list_incidents(resolved_db)}

    @app.get("/incidents/{incident_id}")
    def incident_detail(incident_id: int):
        data = get_incident(resolved_db, incident_id)
        if not data:
            raise HTTPException(status_code=404, detail="Incident not found")
        return data

    @app.post("/incidents/{incident_id}/feedback")
    def incident_feedback(incident_id: int, req: FeedbackRequest):
        data = get_incident(resolved_db, incident_id)
        if not data:
            raise HTTPException(status_code=404, detail="Incident not found")
        fb_id = save_feedback(resolved_db, incident_id, req.correct_root, req.correct_fault, req.note)
        return {"id": fb_id, "incident_id": incident_id}

    @app.get("/incidents/{incident_id}/report", response_class=PlainTextResponse)
    def incident_report(incident_id: int):
        data = get_incident(resolved_db, incident_id)
        if not data:
            raise HTTPException(status_code=404, detail="Incident not found")
        return format_markdown_report(data)

    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

        @app.get("/")
        def index():
            return FileResponse(str(WEB_DIR / "index.html"))

    return app


app = create_app()
