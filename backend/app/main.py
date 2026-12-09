from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.ticket_manager import (
    classify_ticket,
    list_audit_events,
    list_notifications,
    mark_notification_sent,
    record_recurrence_decision,
)

app = FastAPI(
    title="ResolveAI",
    description="Assistente de triagem e gestão operacional de chamados de TI.",
    version="0.2.0",
)


class TicketInput(BaseModel):
    ticket_id: int = Field(gt=0)
    title: str = Field(min_length=1)
    description: str = ""
    asset_id: str | None = None
    sector: str | None = None
    manager: str | None = None


class RecurrenceDecisionInput(BaseModel):
    ticket_id: int = Field(gt=0)
    recurrence_key: str = Field(min_length=1)
    classification: str
    actor: str = Field(min_length=1)
    justification: str = Field(min_length=1)
    evidence: str = ""
    asset_id: str | None = None
    sector: str | None = None
    starts_at: str | None = None
    ends_at: str | None = None


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze")
def analyze_ticket(payload: TicketInput) -> dict[str, Any]:
    return classify_ticket(payload.model_dump())


@app.post("/recurrences/decisions")
def decide_recurrence(payload: RecurrenceDecisionInput) -> dict[str, Any]:
    try:
        return record_recurrence_decision(payload.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.get("/audit")
def audit(ticket_id: int | None = None, limit: int = 100) -> dict[str, Any]:
    return {"events": list_audit_events(ticket_id=ticket_id, limit=limit)}


@app.get("/notifications")
def notifications(status: str | None = None, limit: int = 100) -> dict[str, Any]:
    return {"notifications": list_notifications(status=status, limit=limit)}


@app.post("/notifications/{notification_id}/mark-sent")
def mark_sent(notification_id: int) -> dict[str, Any]:
    try:
        return mark_notification_sent(notification_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
