from typing import Optional
from pathlib import Path

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from email_report import build_report, read_config, send_report
from functools import lru_cache
from pydantic import BaseModel
from .rag_service import RagService
from .agent_service import AgentService

from .data_service import get_service


app = FastAPI(title="Zippto Night Owl API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@lru_cache
def get_rag_service():
    return RagService()


@lru_cache
def get_agent_service():
    return AgentService(get_rag_service(), get_service())


class RagQuestion(BaseModel):
    question: str
    session_id: Optional[str] = None


class AgentAction(BaseModel):
    action_id: str


class AgentCancel(BaseModel):
    action_id: str


def filters(city: Optional[str], hour_band: Optional[str], week: Optional[str],
            experiment_group: Optional[str]):
    return {"city": city, "hour_band": hour_band, "week": week,
            "experiment_group": experiment_group}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/rag/status")
def rag_status():
    return get_rag_service().status()


@app.post("/rag/query")
def rag_query(payload: RagQuestion):
    try:
        return get_rag_service().answer(payload.question)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"RAG provider error: {exc}")


@app.get("/agent/status")
def agent_status():
    return get_agent_service().status()


@app.post("/agent/query")
def agent_query(payload: RagQuestion):
    try:
        return get_agent_service().query(payload.question, payload.session_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Agent provider error: {exc}")


@app.post("/agent/confirm")
def agent_confirm(payload: AgentAction):
    try:
        return get_agent_service().confirm(payload.action_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Action failed: {exc}")


@app.post("/agent/cancel")
def agent_cancel(payload: AgentCancel):
    service = get_agent_service()
    pending = service.pending.pop(payload.action_id, None)
    if pending is None:
        raise HTTPException(status_code=409, detail="Action request expired or was already handled")
    return {"cancelled": True, "action": pending.action}


@app.get("/kpis")
def kpis(city: Optional[str] = None, hour_band: Optional[str] = None,
         week: Optional[str] = None, experiment_group: Optional[str] = None):
    return get_service().kpis(**filters(city, hour_band, week, experiment_group))


@app.get("/trends")
def trends(split: str = "city", city: Optional[str] = None,
           hour_band: Optional[str] = None, week: Optional[str] = None,
           experiment_group: Optional[str] = None):
    return get_service().trends(split, **filters(city, hour_band, week, experiment_group))


@app.get("/drilldown")
def drilldown(level: str = "city", city: Optional[str] = None,
              hour_band: Optional[str] = None, week: Optional[str] = None,
              experiment_group: Optional[str] = None, page: int = Query(1, ge=1),
              page_size: int = Query(20, ge=1, le=200)):
    return get_service().drilldown(
        city=city, level=level, page=page, page_size=page_size,
        hour_band=hour_band, week=week, experiment_group=experiment_group,
    )


@app.get("/economics")
def economics(city: Optional[str] = None, hour_band: Optional[str] = None,
              week: Optional[str] = None, experiment_group: Optional[str] = None):
    return get_service().economics(**filters(city, hour_band, week, experiment_group))


@app.get("/experiment")
def experiment():
    return get_service().experiment()


@app.get("/answers")
def answers():
    return get_service().answers()


@app.get("/options")
def options():
    service = get_service()
    return {
        "city": sorted(service.orders.city.dropna().unique().tolist()),
        "hour_band": ["00-04", "04-10", "10-16", "16-22", "22-24"],
        "week": sorted(service.orders.week.astype(str).dropna().unique().tolist()),
        "experiment_group": sorted(service.orders.grp.dropna().unique().tolist()),
    }


@app.get("/report/status")
def report_status():
    config = read_config()
    return {
        "smtp_configured": bool(config["host"] and config["recipients"]),
        "recipients": len(config["recipients"]),
    }


@app.get("/report/pdf")
def download_report():
    try:
        build_report()
        return FileResponse(
            Path(__file__).resolve().parent.parent / "REPORT.pdf",
            media_type="application/pdf",
            filename="Zippto-Night-Owl-Report.pdf",
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not build PDF: {exc}")


@app.post("/report/email")
def email_report():
    try:
        config = read_config()
        send_report(config)
        return {"sent": True, "recipients": config["recipients"]}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/")
    def frontend():
        return FileResponse(DIST / "index.html")
else:
    STATIC = Path(__file__).resolve().parent.parent / "static"

    @app.get("/")
    def frontend_fallback():
        return FileResponse(STATIC / "index.html")
