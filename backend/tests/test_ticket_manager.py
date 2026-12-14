from app.ticket_manager import recommend_support_route


def test_recommends_n1_for_basic_account_request() -> None:
    route = recommend_support_route(
        {
            "title": "Reset de senha",
            "description": "Usuária precisa desbloquear a conta.",
        }
    )

    assert route["support_level"] == "N1"
    assert route["category_recommendation"] == "Acessos"


def test_recommends_n2_for_local_network_failure() -> None:
    route = recommend_support_route(
        {
            "title": "Wi-Fi da unidade instável",
            "description": "Falha de conectividade na rede local.",
        }
    )

    assert route["support_level"] == "N2"
    assert route["category_recommendation"] == "Rede Local"


def test_critical_erp_outage_is_routed_to_n3_before_n1_match() -> None:
    route = recommend_support_route(
        {
            "title": "ERP indisponível",
            "description": "A produção está parada para todos os usuários.",
        }
    )

    assert route["support_level"] == "N3"
    assert route["category_recommendation"] == "ERP"


def test_n1_escalation_is_routed_to_n2() -> None:
    route = recommend_support_route(
        {
            "title": "Falha no equipamento",
            "description": "Chamado escalonado após tentativa do N1.",
            "escalated_by_n1": True,
        }
    )

    assert route["support_level"] == "N2"
    assert route["category_recommendation"] is None


def test_n1_escalation_overrides_basic_category() -> None:
    route = recommend_support_route(
        {
            "category": "Acessos",
            "title": "Conta bloqueada",
            "description": "Não resolvido pelo N1 dentro do SLA.",
        }
    )

    assert route["support_level"] == "N2"


def test_current_glpi_category_can_supply_a_known_recommendation() -> None:
    route = recommend_support_route(
        {
            "category": "Hardware",
            "title": "Falha no computador",
            "description": "Equipamento não inicia.",
        }
    )

    assert route["support_level"] == "N2"
    assert route["category_recommendation"] == "Hardware"


def test_unknown_ticket_stays_in_initial_triage_without_inventing_category() -> None:
    route = recommend_support_route(
        {"title": "Solicitação", "description": "Verificar o caso."}
    )

    assert route["support_level"] == "N1"
    assert route["category_recommendation"] is None
