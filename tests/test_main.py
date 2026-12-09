"""Testes automatizados da API TicketFlow."""

import pytest
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)

CHAMADO_VALIDO = {
    "titulo": "Impressora não funciona",
    "descricao": "A impressora do 2º andar não liga",
    "solicitante": "Maria",
    "prioridade": "alta",
}


@pytest.fixture(autouse=True)
def limpar_armazenamento():
    """Roda antes de cada teste: zera os chamados para um teste não afetar o outro."""
    main.tickets.clear()
    main.proximo_id = 1


def criar_chamado() -> int:
    """Cria um chamado válido e devolve o id dele."""
    return client.post("/tickets", json=CHAMADO_VALIDO).json()["id"]


def mudar_status(ticket_id: int, status: str):
    return client.patch(f"/tickets/{ticket_id}/status", json={"status": status})


def test_health_retorna_ok():
    resposta = client.get("/health")
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "ok"
    assert resposta.json()["total_chamados"] == 0


def test_criar_chamado_valido():
    resposta = client.post("/tickets", json=CHAMADO_VALIDO)
    assert resposta.status_code == 201
    assert resposta.json()["status"] == "aberto"


def test_titulo_curto_retorna_422():
    resposta = client.post("/tickets", json={**CHAMADO_VALIDO, "titulo": "abc"})
    assert resposta.status_code == 422


def test_prioridade_invalida_retorna_422():
    resposta = client.post("/tickets", json={**CHAMADO_VALIDO, "prioridade": "urgente"})
    assert resposta.status_code == 422


def test_buscar_id_inexistente_retorna_404():
    resposta = client.get("/tickets/999")
    assert resposta.status_code == 404


def test_fluxo_de_status_valido():
    ticket_id = criar_chamado()
    for status in ["em_andamento", "resolvido", "fechado"]:
        resposta = mudar_status(ticket_id, status)
        assert resposta.status_code == 200
        assert resposta.json()["status"] == status


def test_chamado_fechado_nao_muda_de_status():
    ticket_id = criar_chamado()
    for status in ["em_andamento", "resolvido", "fechado"]:
        mudar_status(ticket_id, status)

    resposta = mudar_status(ticket_id, "aberto")
    assert resposta.status_code == 400


def test_nao_pode_pular_etapa():
    ticket_id = criar_chamado()
    resposta = mudar_status(ticket_id, "resolvido")
    assert resposta.status_code == 400


def test_listar_com_filtro_de_status():
    criar_chamado()
    em_andamento = criar_chamado()
    mudar_status(em_andamento, "em_andamento")

    resposta = client.get("/tickets", params={"status": "em_andamento"})
    assert resposta.status_code == 200
    assert [t["id"] for t in resposta.json()] == [em_andamento]


def test_remover_chamado():
    ticket_id = criar_chamado()
    assert client.delete(f"/tickets/{ticket_id}").status_code == 204
    assert client.get(f"/tickets/{ticket_id}").status_code == 404
