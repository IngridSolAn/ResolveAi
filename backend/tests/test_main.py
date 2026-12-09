from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_ticket_returns_priority_sector_sla_and_recurrence_suggestion() -> None:
    response = client.post(
        "/analyze",
        json={
            "ticket_id": 101,
            "title": "Todos os servidores estão fora do ar",
            "description": "Falha crítica na rede de produção.",
            "asset_id": "server-prod",
            "manager": "infra.manager@example.com",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["priority"] in {"P1", "P2"}
    assert payload["sector"] in {"Redes", "Infraestrutura"}
    assert payload["sla"]["response_minutes"] > 0
    assert payload["sla"]["resolution_minutes"] > 0
    assert payload["recurrence"]["requires_manager_confirmation"] is True


def test_manager_must_confirm_recurrence_and_recorded_decision_is_audited() -> None:
    response = client.post(
        "/recurrences/decisions",
        json={
            "ticket_id": 101,
            "recurrence_key": "test-recurrence-key",
            "classification": "maintenance_planned",
            "actor": "Gestor de Redes",
            "justification": "Manutenção preventiva registrada pelo fornecedor.",
            "evidence": "OS-123",
            "sector": "Redes",
            "starts_at": "2026-12-09T02:00:00+00:00",
            "ends_at": "2026-12-09T03:00:00+00:00",
        },
    )

    assert response.status_code == 200
    assert response.json()["classification"] == "maintenance_planned"

    audit_response = client.get("/audit", params={"ticket_id": 101})
    assert audit_response.status_code == 200
    events = audit_response.json()["events"]
    assert any(event["action"] == "recurrence_decision" for event in events)


def test_high_priority_ticket_creates_manager_notification_outbox() -> None:
    response = client.post(
        "/analyze",
        json={
            "ticket_id": 202,
            "title": "Servidor em produção fora do ar",
            "description": "Todos os usuários estão bloqueados.",
            "sector": "Infraestrutura",
            "manager": "infra.manager@example.com",
        },
    )

    assert response.status_code == 200
    assert response.json()["notification_required"] is True

    notifications = client.get(
        "/notifications",
        params={"status": "pending"},
    )
    assert notifications.status_code == 200
    items = notifications.json()["notifications"]
    assert any(
        item["ticket_id"] == 202
        and item["manager"] == "infra.manager@example.com"
        for item in items
    )
