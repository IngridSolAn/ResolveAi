import re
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

def test_historical_numbers_are_not_transferred_into_steps() -> None:
    class HistoricalNumbersKnowledgeBase(StaticKnowledgeBase):
        def search(self, query: str, tenant_id: str, limit: int) -> list[SimilarCase]:
            return [
                SimilarCase(
                    id="1",
                    source="glpi",
                    content="Coletores caem perto das docas 3 e 4; solu\u00e7\u00e3o: AP no canal 11.",
                    distance=0.2,
                )
            ]

    class UnsafeAnalyzer(OfflineAnalyzer):
        def analyze(
            self, ticket: Ticket, similar_cases: Sequence[SimilarCase]
        ) -> AnalysisResult:
            return AnalysisResult(
                diagnostico_e_evidencias="Sintoma semelhante ao chamado #1.",
                nivel_de_confianca={
                    "percentual": 70,
                    "justificativa": "A solu\u00e7\u00e3o parece aplic\u00e1vel.",
                },
                passos_sugeridos_de_teste=[
                    "Verificar docas 3 e 4.",
                    "Mudar o AP para o canal 11.",
                ],
            )

    outcome = run_analysis(
        Ticket(
            id="current",
            title="Coletores caem no galp\u00e3o novo",
            description="Perdem Wi-Fi a cada poucos minutos.",
            tenant_id="0",
        ),
        HistoricalNumbersKnowledgeBase(),
        UnsafeAnalyzer(),
    )

    assert outcome.result.nivel_de_confianca.percentual == 45
    assert "#1" in outcome.result.diagnostico_e_evidencias
    assert all(
        not re.search(r"(?<!\w)(?:3|4|11)(?!\w)", step)
        for step in outcome.result.passos_sugeridos_de_teste
    )
    assert any("aprova\u00e7\u00e3o" in step for step in outcome.result.passos_sugeridos_de_teste)
