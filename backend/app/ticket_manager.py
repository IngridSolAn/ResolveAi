from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


DB_PATH = Path(os.environ.get("RESOLVEAI_DB_PATH", "resolveai.db"))
DB_LOCK = threading.Lock()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_database() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                occurred_at TEXT NOT NULL,
                ticket_id TEXT,
                asset_id TEXT,
                sector TEXT,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                justification TEXT NOT NULL,
                payload TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS recurrence_decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT NOT NULL,
                recurrence_key TEXT NOT NULL,
                classification TEXT NOT NULL,
                actor TEXT NOT NULL,
                justification TEXT NOT NULL,
                evidence TEXT,
                starts_at TEXT,
                ends_at TEXT,
                occurred_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT NOT NULL,
                sector TEXT NOT NULL,
                manager TEXT NOT NULL,
                priority TEXT NOT NULL,
                reason TEXT NOT NULL,
                sla_deadline TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
            """
        )


ensure_database()


def normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.casefold())
    without_accents = "".join(
        character
        for character in normalized
        if not unicodedata.combining(character)
    )
    return " ".join(without_accents.strip().split())


def detect_sector(title: str, description: str) -> str:
    text = normalize(f"{title} {description}")
    rules = [
        ("Seguranca", ("seguranca", "antivirus", "malware", "virus", "intrusao", "firewall")),
        ("Redes", ("rede", "switch", "roteador", "wi-fi", "wifi", "internet", "latencia", "porta")),
        ("Infraestrutura", ("servidor", "backup", "storage", "vmware", "servidor", "monitoramento")),
        ("Microsoft 365", ("outlook", "email", "exchange", "teams", "office 365", "sharepoint")),
        ("Aplicacoes", ("sistema", "aplicacao", "erro", "login", "portal")),
        ("Suporte", ("impressora", "notebook", "computador", "usuario", "periferico")),
    ]
    for sector, keywords in rules:
        if any(keyword in text for keyword in keywords):
            return sector
    return "N1 Suporte"


def classify_impact_urgency(title: str, description: str) -> tuple[str, str]:
    text = normalize(f"{title} {description}")
    high_impact = (
        "indisponivel",
        "fora do ar",
        "todos",
        "intermitente geral",
        "seguranca",
        "intrusao",
        "malware",
        "producao parada",
    )
    high_urgency = (
        "critico",
        "urgente",
        "agora",
        "bloqueado",
        "caindo",
        "corrente",
        "parado",
        "data vazada",
    )
    impact = "Alto" if any(term in text for term in high_impact) else "Medio"
    urgency = "Alta" if any(term in text for term in high_urgency) else "Media"
    if impact == "Medio" and urgency == "Media":
        if any(term in text for term in ("impressora", "aplicativo local", "duvida")):
            impact = "Baixo"
            urgency = "Baixa"
    return impact, urgency


def priority_for(impact: str, urgency: str) -> str:
    if impact == "Alto" and urgency == "Alta":
        return "P1"
    if impact in ("Alto", "Medio") and urgency in ("Alta", "Media"):
        return "P2"
    if impact == "Baixo" or urgency == "Baixa":
        return "P4"
    return "P3"


ROUTING_RULES = (
    (
        "N3",
        "Segurança",
        (
            "seguranca",
            "malware",
            "intrusao",
            "ransomware",
            "firewall principal",
            "roteamento principal",
        ),
    ),
    (
        "N3",
        "Servidores",
        (
            "queda de servidor",
            "servidor indisponivel",
            "servidores indisponiveis",
            "servidor virtual",
            "vmware",
            "hyper-v",
            "virtualizacao",
        ),
    ),
    (
        "N3",
        "Banco de Dados",
        (
            "banco de dados",
            "database",
            "sql server",
            "corrupcao de banco",
            "lentidao critica de banco",
        ),
    ),
    (
        "N3",
        "ERP",
        (
            "erp",
            "wms",
            "codigo fonte",
            "arquitetura de sistema",
            "bug no sistema",
            "suporte do fabricante",
            "fornecedor",
        ),
    ),
    (
        "N2",
        "Hardware",
        (
            "hardware",
            "troca de peca",
            "substituicao de peca",
            "falha na estacao",
            "memoria",
            "disco",
        ),
    ),
    (
        "N2",
        "Rede Local",
        (
            "rede local",
            "wi-fi",
            "wifi",
            "conectividade local",
            "switch",
            "roteador local",
        ),
    ),
    (
        "N2",
        "Coletor de Dados",
        ("coletor de dados", "coletor", "scanner"),
    ),
    (
        "N2",
        "Hardware",
        ("permissoes complexas", "servidor de arquivos"),
    ),
    (
        "N1",
        "Acessos",
        (
            "senha",
            "desbloqueio de conta",
            "acesso basico",
            "login",
            "conta bloqueada",
        ),
    ),
    (
        "N1",
        "Impressora",
        ("impressora", "fila de impressao"),
    ),
    (
        "N1",
        "Software Básico",
        (
            "instalacao de software",
            "software homologado",
            "configuracao basica de email",
            "configuracao basica de e-mail",
        ),
    ),
    (
        "N1",
        "Dúvidas",
        ("duvida", "orientacao", "como fazer"),
    ),
)


def recommend_support_route(payload: dict[str, Any]) -> dict[str, str | None]:
    title = str(payload.get("title", ""))
    description = str(payload.get("description", ""))
    category = str(payload.get("category") or "")
    text = normalize(f"{category} {title} {description}")
    category_text = normalize(category)
    category_rules = (
        ("N3", "Servidores", ("servidores",)),
        ("N3", "Banco de Dados", ("banco de dados",)),
        ("N3", "ERP", ("erp",)),
        ("N3", "Segurança", ("seguranca",)),
        ("N2", "Hardware", ("hardware",)),
        ("N2", "Rede Local", ("rede local",)),
        ("N2", "Coletor de Dados", ("coletor de dados",)),
        ("N1", "Acessos", ("acessos",)),
        ("N1", "Dúvidas", ("duvidas",)),
        ("N1", "Impressora", ("impressora",)),
        ("N1", "Software Básico", ("software basico",)),
    )
    for level, category_name, terms in ROUTING_RULES:
        if level == "N3" and any(term in text for term in terms):
            return {
                "support_level": level,
                "category_recommendation": category_name,
                "routing_reason": (
                    f"Regra de {level}: o chamado corresponde ao tema "
                    f"{category_name}."
                ),
            }

    for level, category_name, terms in category_rules:
        if level == "N3" and any(term in category_text for term in terms):
            return {
                "support_level": level,
                "category_recommendation": category_name,
                "routing_reason": (
                    f"A categoria atual corresponde à fila de atendimento {level}."
                ),
            }

    impact = normalize(str(payload.get("impact") or ""))
    urgency = normalize(str(payload.get("urgency") or ""))
    critical_terms = (
        "critico",
        "empresa parada",
        "setor parado",
        "producao parada",
        "todos os usuarios",
        "servico indisponivel",
    )
    if any(term in text for term in critical_terms) or (
        impact in {"alto", "muito alto", "5"}
        and urgency in {"alta", "muito alta", "critica", "5"}
    ):
        return {
            "support_level": "N3",
            "category_recommendation": None,
            "routing_reason": (
                "Impacto ou urgência crítica exige avaliação do suporte especializado N3."
            ),
        }

    escalation_terms = (
        "escalonado pelo n1",
        "nao resolvido pelo n1",
        "nao resolvido no n1",
        "nao resolvido dentro do sla",
        "sla do n1 vencido",
        "sla estourado",
    )
    escalated = payload.get("escalated_by_n1") is True or any(
        term in text for term in escalation_terms
    )
    if escalated:
        return {
            "support_level": "N2",
            "category_recommendation": None,
            "routing_reason": (
                "O chamado foi escalonado pelo N1 e requer investigação do N2."
            ),
        }

    for level, category_name, terms in category_rules:
        if level == "N2" and any(term in category_text for term in terms):
            return {
                "support_level": level,
                "category_recommendation": category_name,
                "routing_reason": (
                    f"A categoria atual corresponde à fila de atendimento {level}."
                ),
            }

    for level, category_name, terms in ROUTING_RULES:
        if level == "N2" and any(term in text for term in terms):
            return {
                "support_level": level,
                "category_recommendation": category_name,
                "routing_reason": (
                    f"Regra de {level}: o chamado corresponde ao tema "
                    f"{category_name}."
                ),
            }

    for level, category_name, terms in category_rules:
        if level == "N1" and any(term in category_text for term in terms):
            return {
                "support_level": level,
                "category_recommendation": category_name,
                "routing_reason": (
                    f"A categoria atual corresponde à fila de atendimento {level}."
                ),
            }

    for level, category_name, terms in ROUTING_RULES:
        if level == "N1" and any(term in text for term in terms):
            return {
                "support_level": level,
                "category_recommendation": category_name,
                "routing_reason": (
                    f"Regra de {level}: o chamado corresponde ao tema "
                    f"{category_name}."
                ),
            }

    return {
        "support_level": "N1",
        "category_recommendation": None,
        "routing_reason": (
            "Encaminhamento inicial para triagem; não há evidência suficiente "
            "para recomendar um nível mais especializado."
        ),
    }


def sla_for(priority: str) -> dict[str, int]:
    return {
        "P1": {"response_minutes": 15, "resolution_minutes": 240},
        "P2": {"response_minutes": 30, "resolution_minutes": 480},
        "P3": {"response_minutes": 120, "resolution_minutes": 1440},
        "P4": {"response_minutes": 480, "resolution_minutes": 4320},
    }[priority]


def recurrence_key(
    ticket_id: int | str,
    sector: str,
    asset_id: str | None,
    title: str,
) -> str:
    basis = f"{ticket_id}:{sector}:{asset_id or ''}:{normalize(title)}"
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()


def is_planned_maintenance(
    recurrence_key: str,
    observed_at: datetime,
) -> bool:
    with DB_LOCK, sqlite3.connect(DB_PATH) as connection:
        row = connection.execute(
            """
            SELECT starts_at, ends_at
            FROM recurrence_decisions
            WHERE recurrence_key = ? AND classification = 'maintenance_planned'
            ORDER BY id DESC
            LIMIT 1
            """,
            (recurrence_key,),
        ).fetchone()
    if not row:
        return False
    starts_at = datetime.fromisoformat(row[0])
    ends_at = datetime.fromisoformat(row[1])
    return starts_at <= observed_at <= ends_at


def classify_ticket(payload: dict[str, Any]) -> dict[str, Any]:
    ticket_id = str(payload["ticket_id"]).strip()
    if not ticket_id:
        raise ValueError("ticket_id e obrigatorio")
    title = str(payload.get("title", "")).strip()
    description = str(payload.get("description", "")).strip()
    asset_id = str(payload.get("asset_id") or payload.get("device_id") or "").strip() or None

    impact, urgency = classify_impact_urgency(title, description)
    sector = str(payload.get("sector") or detect_sector(title, description)).strip()
    priority = priority_for(impact, urgency)
    sla = sla_for(priority)
    route = recommend_support_route(payload)
    now = utc_now()
    resolution_deadline = now + timedelta(minutes=sla["resolution_minutes"])
    key = recurrence_key(ticket_id, sector, asset_id, title)

    planned = is_planned_maintenance(key, now)
    recurrence_status = "planned_maintenance" if planned else "requires_manager_confirmation"

    with DB_LOCK, sqlite3.connect(DB_PATH) as connection:
        if priority in ("P1", "P2"):
            manager = str(payload.get("manager") or payload.get("sector_manager") or "").strip()
            if manager:
                existing = connection.execute(
                    """
                    SELECT 1 FROM notifications
                    WHERE ticket_id = ? AND priority = ? AND status = 'pending'
                    LIMIT 1
                    """,
                    (ticket_id, priority),
                ).fetchone()
                if existing is None:
                    connection.execute(
                        """
                        INSERT INTO notifications (
                            ticket_id, sector, manager, priority, reason,
                            sla_deadline, status, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
                        """,
                        (
                            ticket_id,
                            sector,
                            manager,
                            priority,
                            f"Chamado {priority} com impacto {impact} e urgencia {urgency}.",
                            resolution_deadline.isoformat(),
                            now.isoformat(),
                        ),
                    )

    return {
        "diagnostico_e_evidencias": (
            f"O chamado foi sugerido para o setor {sector}. "
            f"A prioridade inicial é {priority}, baseada em impacto {impact} e urgência {urgency}. "
            "Esta é uma recomendação para validação humana."
        ),
        "nivel_de_confianca": {
            "percentual": 70,
            "justificativa": "A classificação usa impacto, urgência e palavras-chave do chamado.",
        },
        "passos_sugeridos_de_teste": [
            "Validar o impacto real e o número de usuários ou serviços afetados.",
            "Validar a urgência e confirmar o setor responsável.",
            "Confirmar se existe manutenção planejada ou padrão recorrente conhecido.",
        ],
        "ticket_id": ticket_id,
        "sector": sector,
        "impact": impact,
        "urgency": urgency,
        "priority": priority,
        **route,
        "sla": sla,
        "sla_resolution_deadline": resolution_deadline.isoformat(),
        "recurrence": {
            "status": recurrence_status,
            "key": key,
            "requires_manager_confirmation": True,
        },
        "notification_required": priority in ("P1", "P2"),
    }


def record_recurrence_decision(payload: dict[str, Any]) -> dict[str, Any]:
    classification = str(payload["classification"])
    allowed = {"recurring_confirmed", "normal_recurring", "maintenance_planned", "discarded"}
    if classification not in allowed:
        raise ValueError("classificacao invalida")

    starts_at = payload.get("starts_at")
    ends_at = payload.get("ends_at")
    if classification == "maintenance_planned":
        if not starts_at or not ends_at:
            raise ValueError("maintenance_planned requer starts_at e ends_at")
        start = datetime.fromisoformat(str(starts_at))
        end = datetime.fromisoformat(str(ends_at))
        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("starts_at e ends_at devem incluir fuso horario")
        if end <= start:
            raise ValueError("ends_at deve ser posterior a starts_at")

    now = utc_now()
    ticket_id = str(payload["ticket_id"]).strip()
    if not ticket_id:
        raise ValueError("ticket_id e obrigatorio")
    recurrence_key_value = str(payload["recurrence_key"])
    actor = str(payload["actor"]).strip()
    justification = str(payload["justification"]).strip()
    evidence = str(payload.get("evidence") or "").strip()
    if not actor or not justification:
        raise ValueError("actor e justification sao obrigatorios")

    with DB_LOCK, sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            INSERT INTO recurrence_decisions (
                ticket_id, recurrence_key, classification, actor, justification,
                evidence, starts_at, ends_at, occurred_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                recurrence_key_value,
                classification,
                actor,
                justification,
                evidence,
                starts_at,
                ends_at,
                now.isoformat(),
            ),
        )
        connection.execute(
            """
            INSERT INTO audit_events (
                occurred_at, ticket_id, asset_id, sector, action, actor,
                justification, payload
            ) VALUES (?, ?, ?, ?, 'recurrence_decision', ?, ?, ?)
            """,
            (
                now.isoformat(),
                ticket_id,
                str(payload.get("asset_id") or ""),
                str(payload.get("sector") or ""),
                actor,
                justification,
                json.dumps(
                    {
                        "classification": classification,
                        "recurrence_key": recurrence_key_value,
                    },
                    ensure_ascii=False,
                ),
            ),
        )

    return {
        "status": "recorded",
        "classification": classification,
        "ticket_id": ticket_id,
        "occurred_at": now.isoformat(),
    }


def list_audit_events(
    ticket_id: int | str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    query = "SELECT id, occurred_at, ticket_id, asset_id, sector, action, actor, justification, payload FROM audit_events"
    parameters: list[Any] = []
    if ticket_id is not None:
        query += " WHERE ticket_id = ?"
        parameters.append(ticket_id)
    query += " ORDER BY id DESC LIMIT ?"
    parameters.append(max(1, min(limit, 500)))

    with sqlite3.connect(DB_PATH) as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [
        {
            "id": row[0],
            "occurred_at": row[1],
            "ticket_id": row[2],
            "asset_id": row[3],
            "sector": row[4],
            "action": row[5],
            "actor": row[6],
            "justification": row[7],
            "payload": row[8],
        }
        for row in rows
    ]


def list_notifications(status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    query = "SELECT id, ticket_id, sector, manager, priority, reason, sla_deadline, status, created_at FROM notifications"
    parameters: list[Any] = []
    if status:
        query += " WHERE status = ?"
        parameters.append(status)
    query += " ORDER BY id DESC LIMIT ?"
    parameters.append(max(1, min(limit, 500)))

    with sqlite3.connect(DB_PATH) as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [
        {
            "id": row[0],
            "ticket_id": row[1],
            "sector": row[2],
            "manager": row[3],
            "priority": row[4],
            "reason": row[5],
            "sla_deadline": row[6],
            "status": row[7],
            "created_at": row[8],
        }
        for row in rows
    ]


def mark_notification_sent(notification_id: int) -> dict[str, Any]:
    with DB_LOCK, sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute(
            "UPDATE notifications SET status = 'sent' WHERE id = ?",
            (notification_id,),
        )
        if cursor.rowcount != 1:
            raise LookupError("Notificacao nao encontrada")
    return {"id": notification_id, "status": "sent"}
