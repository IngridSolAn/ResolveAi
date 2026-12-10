"""Modelos neutros do núcleo do ResolveAI.

Nada aqui conhece GLPI, Zammad, Jira etc. Cada conector traduz os dados da
sua plataforma para estes modelos, e o núcleo trabalha só com eles.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.security import sanitize_output_text, sanitize_text


class Ticket(BaseModel):
    """Chamado em análise, vindo de qualquer plataforma de ITSM."""

    id: str = Field(min_length=1)
    title: str = ""
    description: str = ""
    # Escopo de isolamento dos dados (entidade no GLPI, organização no Zammad,
    # projeto no Jira...). A busca de casos parecidos nunca sai deste escopo;
    # sem ele, a análise é feita sem histórico.
    tenant_id: str | None = None

    @field_validator("title", "description", mode="before")
    @classmethod
    def mask_ticket_text(cls, value: str) -> str:
        return sanitize_text(value) if isinstance(value, str) else value


class ResolvedTicket(BaseModel):
    """Chamado já solucionado, usado como conhecimento para o RAG."""

    source: str = Field(min_length=1)  # ex.: "glpi"
    id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    title: str = ""
    description: str = ""
    solutions: list[str] = Field(default_factory=list)
    followups: list[str] = Field(default_factory=list)
    updated_at: str  # "AAAA-MM-DD HH:MM:SS" em UTC

    @field_validator("title", "description", mode="before")
    @classmethod
    def mask_ticket_text(cls, value: str) -> str:
        return sanitize_text(value) if isinstance(value, str) else value

    @field_validator("solutions", "followups")
    @classmethod
    def mask_ticket_notes(cls, values: list[str]) -> list[str]:
        return [sanitize_text(value) for value in values]

    def to_document(self) -> str:
        sections = [
            f"Chamado: {self.title}",
            f"Descrição: {self.description}",
            "Solução: " + "\n".join(self.solutions),
        ]
        if self.followups:
            sections.append("Acompanhamentos: " + "\n".join(self.followups))
        return "\n\n".join(sections)


class SimilarCase(BaseModel):
    """Caso recuperado da base de conhecimento."""

    id: str
    source: str
    content: str
    distance: float | None = None

    @field_validator("content", mode="before")
    @classmethod
    def mask_case_content(cls, value: str) -> str:
        return sanitize_text(value) if isinstance(value, str) else value


class ConfidenceLevel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    percentual: int = Field(ge=0, le=100)
    justificativa: str = Field(min_length=1, max_length=500)


class AnalysisResult(BaseModel):
    """Contrato de resposta do /analyze, consumido pelo plugin do GLPI."""

    model_config = ConfigDict(extra="forbid", strict=True)

    diagnostico_e_evidencias: str = Field(min_length=1, max_length=2000)
    nivel_de_confianca: ConfidenceLevel
    passos_sugeridos_de_teste: list[
        Annotated[str, Field(min_length=1, max_length=500)]
    ] = Field(max_length=10)

    @field_validator("diagnostico_e_evidencias", mode="before")
    @classmethod
    def mask_diagnosis(cls, value: object) -> object:
        return sanitize_output_text(value) if isinstance(value, str) else value

    @field_validator("passos_sugeridos_de_teste")
    @classmethod
    def mask_test_steps(cls, values: list[str]) -> list[str]:
        return [sanitize_output_text(value) for value in values]

    @field_validator("nivel_de_confianca")
    @classmethod
    def mask_confidence_justification(
        cls, value: ConfidenceLevel
    ) -> ConfidenceLevel:
        return value.model_copy(
            update={"justificativa": sanitize_output_text(value.justificativa)}
        )
