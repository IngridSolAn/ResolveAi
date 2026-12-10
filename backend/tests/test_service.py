from collections.abc import Sequence

from app.core.models import AnalysisResult, SimilarCase, Ticket
from app.core.service import analyze_ticket, run_analysis
from app.llm.offline import OfflineAnalyzer


class StaticKnowledgeBase:
    def upsert(self, tickets: object) -> None: ...

    def search(self, query: str, tenant_id: str, limit: int) -> list[SimilarCase]:
        return [
            SimilarCase(id="1", source="glpi", content="Wi-Fi", distance=0.31),
            SimilarCase(id="6", source="glpi", content="Sinal", distance=0.44),
            SimilarCase(id="3", source="glpi", content="ERP", distance=0.56),
        ]


class CaptureAnalyzer(OfflineAnalyzer):
    def __init__(self) -> None:
        self.cases: list[SimilarCase] = []

    def analyze(
        self, ticket: Ticket, similar_cases: Sequence[SimilarCase]
    ) -> AnalysisResult:
        self.cases = list(similar_cases)
        return super().analyze(ticket, similar_cases)


def test_max_distance_drops_unrelated_cases() -> None:
    analyzer = CaptureAnalyzer()
    ticket = Ticket(id="7", title="Coletor cai do Wi-Fi", tenant_id="0")

    analyze_ticket(ticket, StaticKnowledgeBase(), analyzer, max_distance=0.5)

    assert [case.id for case in analyzer.cases] == ["1", "6"]


def test_without_max_distance_keeps_all_cases() -> None:
    analyzer = CaptureAnalyzer()
    ticket = Ticket(id="7", title="Coletor cai do Wi-Fi", tenant_id="0")

    analyze_ticket(ticket, StaticKnowledgeBase(), analyzer)

    assert len(analyzer.cases) == 3


def test_analysis_masks_references_to_cases_not_supplied_to_the_model() -> None:
    class ReferenceAnalyzer(OfflineAnalyzer):
        def analyze(
            self, ticket: Ticket, similar_cases: Sequence[SimilarCase]
        ) -> AnalysisResult:
            return AnalysisResult(
                diagnostico_e_evidencias="Caso recebido #1; dado externo #999.",
                nivel_de_confianca={
                    "percentual": 50,
                    "justificativa": "Referência externa #999.",
                },
                passos_sugeridos_de_teste=["Verificar o chamado #999."],
            )

    outcome = run_analysis(
        Ticket(id="7", title="Wi-Fi", tenant_id="0"),
        StaticKnowledgeBase(),
        ReferenceAnalyzer(),
        max_distance=0.5,
    )

    assert "#1" in outcome.result.diagnostico_e_evidencias
    assert "#999" not in outcome.result.diagnostico_e_evidencias
    assert "#999" not in outcome.result.nivel_de_confianca.justificativa
    assert "#999" not in outcome.result.passos_sugeridos_de_teste[0]
