from app.main import app


def test_core_api_routes_are_registered():
    paths = app.openapi()["paths"]
    expected = [
        "/api/v1/auth/login",
        "/api/v1/obras/",
        "/api/v1/obras/{obra_id}/usuarios",
        "/api/v1/obras/{obra_id}/usuarios/{usuario_id}",
        "/api/v1/materiais/",
        "/api/v1/estoque/",
        "/api/v1/movimentacoes/",
        "/api/v1/solicitacoes/",
        "/api/v1/pedidos/",
        "/api/v1/pedidos/{pedido_id}/status",
        "/api/v1/pedidos/itens/{item_id}/receber",
        "/api/v1/fornecedores/",
        "/api/v1/inventario/",
        "/api/v1/auditoria/",
    ]
    for path in expected:
        assert path in paths


def test_login_contract_uses_form_based_oauth2():
    schema = app.openapi()["components"]["securitySchemes"]
    oauth = next(item for item in schema.values() if item["type"] == "oauth2")
    assert oauth["flows"]["password"]["tokenUrl"] == "/api/v1/auth/login"


def test_health_and_readiness_routes_are_available():
    paths = app.openapi()["paths"]
    assert "/health" in paths
    assert "/ready" in paths
