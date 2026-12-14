"""Casos de uso do núcleo: analisar um chamado e indexar o histórico."""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from app.core.models import AnalysisResult, ConfidenceLevel, SimilarCase, Ticket
from app.core.ports import Analyzer, KnowledgeBase, TicketSource
from app.security import (
    PromptInjectionDetected,
    apply_output_guardrail,
    redact_unprovided_case_references,
)

LOGGER = logging.getLogger("resolveai.core")
INITIAL_WATERMARK = "1970-01-01 00:00:00"
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"


@dataclass
class AnalysisOutcome:
    """Resultado da análise mais o que aconteceu no RAG (para a telemetria)."""

    result: AnalysisResult
    retrieved: list[SimilarCase] = field(default_factory=list)
    used: list[SimilarCase] = field(default_factory=list)

    @property
    def best_distance(self) -> float | None:
        distances = [case.distance for case in self.retrieved if case.distance is not None]
        return min(distances) if distances else None

    @property
    def cited(self) -> list[SimilarCase]:
        """Casos enviados à IA que ela citou pelo ID no diagnóstico."""
        text = self.result.diagnostico_e_evidencias
        return [case for case in self.used if f"#{case.id}" in text]


_CASE_NUMBER = re.compile(r"(?<!\w)\d+(?!\w)")


def _has_unverified_case_numbers(
    ticket: Ticket, cases: list[SimilarCase], result: AnalysisResult
) -> bool:
    """Detect technical numbers copied into steps from retrieved cases only."""
    current_text = f"{ticket.title}\n{ticket.description}"
    current_numbers = set(_CASE_NUMBER.findall(current_text))
    historical_numbers = {
        number
        for case in cases
        for number in _CASE_NUMBER.findall(case.content)
    }
    historical_numbers.difference_update(current_numbers)
    historical_numbers.difference_update(case.id for case in cases)
    suggested_numbers = set(
        _CASE_NUMBER.findall("\n".join(result.passos_sugeridos_de_teste))
    )
    return bool(historical_numbers.intersection(suggested_numbers))


def _safe_historical_fallback(
    ticket: Ticket, cases: list[SimilarCase]
) -> AnalysisResult:
    """Keep the similar-case signal while removing unverified old parameters."""
    case_ids = ", ".join(f"#{case.id}" for case in cases[:3])
    title = ticket.title or "sem título informado"
    return AnalysisResult(
        diagnostico_e_evidencias=(
            f"O chamado atual ({title}) tem semelhança com o histórico recuperado "
            f"({case_ids}). A resposta gerada reutilizou números técnicos presentes "
            "somente nos casos anteriores; esses parâmetros foram omitidos. A causa "
            "e a solução histórica são hipóteses que precisam ser validadas no "
            "ambiente atual."
        ),
        nivel_de_confianca=ConfidenceLevel(
            percentual=45,
            justificativa=(
                "Há casos anteriores semelhantes, mas os parâmetros específicos "
                "deles não foram confirmados para este ambiente."
            ),
        ),
        passos_sugeridos_de_teste=[
            "Compare um coletor afetado com outro não afetado e registre o horário das desconexões.",
            "Observe os registros e os níveis de sinal disponíveis para os equipamentos e a área atuais, sem alterar configurações.",
            "Confira a configuração atual dos pontos de acesso e possíveis interferências usando somente consultas de leitura.",
            "Se os dados confirmarem a hipótese, prepare uma proposta de mudança para revisão e aprovação do responsável técnico.",
        ],
    )

def run_analysis(
    ticket: Ticket,
    knowledge_base: KnowledgeBase | None,
    analyzer: Analyzer,
    limit: int = 5,
    max_distance: float | None = None,
) -> AnalysisOutcome:
    """Recupera casos parecidos (RAG) e pede o diagnóstico ao analisador.

    `max_distance` descarta casos pouco parecidos antes de enviá-los à IA:
    casos irrelevantes no contexto confundem principalmente modelos menores.
    """
    retrieved: list[SimilarCase] = []
    query = f"{ticket.title}\n{ticket.description}".strip()
    if knowledge_base is not None and ticket.tenant_id and query:
        try:
            retrieved = knowledge_base.search(query, ticket.tenant_id, limit)
        except PromptInjectionDetected:
            raise
        except Exception as error:
            # Sem histórico a análise continua: o prompt já orienta o modelo a
            # declarar que não encontrou casos semelhantes.
            LOGGER.error(
                "Falha ao consultar a base de conhecimento (erro %s).",
                type(error).__name__,
            )
    used = retrieved
    if max_distance is not None:
        used = [
            case
            for case in retrieved
            if case.distance is None or case.distance <= max_distance
        ]
    result = analyzer.analyze(ticket, used)
    if _has_unverified_case_numbers(ticket, used, result):
        LOGGER.warning(
            "Discarding technical numbers copied from historical cases in ticket %s.",
            ticket.id,
        )
        result = _safe_historical_fallback(ticket, used)
    allowed_ids = {case.id for case in used}
    result_data = apply_output_guardrail(result.model_dump())
    result_data["diagnostico_e_evidencias"] = redact_unprovided_case_references(
        result_data["diagnostico_e_evidencias"], allowed_ids
    )
    result_data["nivel_de_confianca"]["justificativa"] = (
        redact_unprovided_case_references(
            result_data["nivel_de_confianca"]["justificativa"], allowed_ids
        )
    )
    result_data["passos_sugeridos_de_teste"] = [
        redact_unprovided_case_references(step, allowed_ids)
        for step in result_data["passos_sugeridos_de_teste"]
    ]
    return AnalysisOutcome(
        result=AnalysisResult.model_validate(result_data),
        retrieved=retrieved,
        used=used,
    )


def analyze_ticket(
    ticket: Ticket,
    knowledge_base: KnowledgeBase | None,
    analyzer: Analyzer,
    limit: int = 5,
    max_distance: float | None = None,
) -> AnalysisResult:
    """Atalho para `run_analysis` quando só o resultado interessa."""
    return run_analysis(ticket, knowledge_base, analyzer, limit, max_distance).result


def _load_watermark(path: Path) -> str:
    if not path.exists():
        return INITIAL_WATERMARK
    try:
        watermark = json.loads(path.read_text(encoding="utf-8"))["last_date_mod"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise RuntimeError(f"Could not read RAG sync state at {path}.") from error
    if not isinstance(watermark, str) or not watermark.strip():
        raise RuntimeError(f"Invalid last_date_mod in RAG sync state at {path}.")
    return watermark


def _save_watermark(path: Path, watermark: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary_path.write_text(
            json.dumps({"last_date_mod": watermark}, indent=2), encoding="utf-8"
        )
        os.replace(temporary_path, path)
    except OSError as error:
        raise RuntimeError(f"Could not save RAG sync state at {path}.") from error


def index_incremental(
    source: TicketSource,
    knowledge_base: KnowledgeBase,
    state_path: Path,
    overlap_seconds: int = 300,
    batch_size: int = 100,
) -> int:
    """Indexa os chamados solucionados alterados desde a última sincronização."""
    if overlap_seconds < 0:
        raise ValueError("overlap_seconds must be zero or greater.")
    if batch_size < 1:
        raise ValueError("batch_size must be greater than zero.")

    watermark = _load_watermark(state_path)
    since = datetime.strptime(watermark, DATETIME_FORMAT) - timedelta(
        seconds=overlap_seconds
    )
    since_value = since.strftime(DATETIME_FORMAT)

    tickets, newest_seen = source.fetch_resolved_since(since_value)
    newest = max(watermark, newest_seen)

    for start in range(0, len(tickets), batch_size):
        knowledge_base.upsert(tickets[start : start + batch_size])

    _save_watermark(state_path, newest)
    LOGGER.info(
        "Indexed %s tickets from %s through %s.", len(tickets), source.name, newest
    )
    return len(tickets)
