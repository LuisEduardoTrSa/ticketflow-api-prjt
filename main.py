"""TicketFlow - API de help desk para abertura e acompanhamento de chamados de TI."""

import logging
import os
import time
from datetime import datetime
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Configuração (variáveis de ambiente)
# ---------------------------------------------------------------------------
APP_VERSION = os.getenv("APP_VERSION", "1.1.0")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
APP_PORT = int(os.getenv("APP_PORT", "8000"))

# ---------------------------------------------------------------------------
# Logs
# ---------------------------------------------------------------------------
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("ticketflow")

# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------
Prioridade = Literal["baixa", "media", "alta"]
Status = Literal["aberto", "em_andamento", "resolvido", "fechado"]


class TicketEntrada(BaseModel):
    """Dados enviados pelo usuário para abrir um chamado."""

    titulo: str = Field(min_length=5)
    descricao: str
    solicitante: str
    prioridade: Prioridade


class Ticket(TicketEntrada):
    """Chamado completo, como fica guardado e como é devolvido pela API."""

    id: int
    status: Status
    criado_em: datetime


class StatusEntrada(BaseModel):
    status: Status


# ---------------------------------------------------------------------------
# Armazenamento em memória e regras de negócio
# ---------------------------------------------------------------------------
tickets: dict[int, Ticket] = {}
proximo_id = 1

# Cada status só pode avançar para o próximo da fila (não pode pular etapas)
PROXIMO_STATUS = {
    "aberto": "em_andamento",
    "em_andamento": "resolvido",
    "resolvido": "fechado",
}


def buscar_ou_404(ticket_id: int) -> Ticket:
    if ticket_id not in tickets:
        logger.warning("Chamado %s não encontrado", ticket_id)
        raise HTTPException(status_code=404, detail="Chamado não encontrado")
    return tickets[ticket_id]


# ---------------------------------------------------------------------------
# Aplicação e middleware de log
# ---------------------------------------------------------------------------
app = FastAPI(
    title="TicketFlow",
    description="API de help desk para abertura e acompanhamento de chamados de TI",
    version=APP_VERSION,
)


@app.middleware("http")
async def logar_requisicao(request: Request, call_next):
    inicio = time.perf_counter()
    try:
        resposta = await call_next(request)
    except Exception:
        logger.exception("Erro inesperado em %s %s", request.method, request.url.path)
        raise
    tempo_ms = (time.perf_counter() - inicio) * 1000
    logger.info(
        "%s %s -> %s (%.1f ms)",
        request.method, request.url.path, resposta.status_code, tempo_ms,
    )
    return resposta


# ---------------------------------------------------------------------------
# Rotas
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok", "versao": APP_VERSION, "total_chamados": len(tickets)}


@app.post("/tickets", status_code=201)
def criar_ticket(dados: TicketEntrada) -> Ticket:
    global proximo_id
    ticket = Ticket(
        id=proximo_id,
        status="aberto",
        criado_em=datetime.now(),
        **dados.model_dump(),
    )
    tickets[ticket.id] = ticket
    proximo_id += 1
    logger.info("Chamado %s criado (prioridade %s)", ticket.id, ticket.prioridade)
    return ticket


@app.get("/tickets")
def listar_tickets(status: Status | None = None) -> list[Ticket]:
    if status is None:
        return list(tickets.values())
    return [t for t in tickets.values() if t.status == status]


@app.get("/tickets/{ticket_id}")
def buscar_ticket(ticket_id: int) -> Ticket:
    return buscar_ou_404(ticket_id)


@app.patch("/tickets/{ticket_id}/status")
def alterar_status(ticket_id: int, dados: StatusEntrada) -> Ticket:
    ticket = buscar_ou_404(ticket_id)

    if ticket.status == "fechado":
        logger.warning("Chamado %s está fechado e não pode mudar de status", ticket_id)
        raise HTTPException(status_code=400, detail="Chamado fechado não pode mudar de status")

    if dados.status != PROXIMO_STATUS[ticket.status]:
        logger.warning(
            "Chamado %s: transição inválida de %s para %s",
            ticket_id, ticket.status, dados.status,
        )
        raise HTTPException(
            status_code=400,
            detail=f"De '{ticket.status}' só é possível ir para '{PROXIMO_STATUS[ticket.status]}'",
        )

    logger.info("Chamado %s: status %s -> %s", ticket_id, ticket.status, dados.status)
    ticket.status = dados.status
    return ticket


@app.delete("/tickets/{ticket_id}", status_code=204)
def remover_ticket(ticket_id: int):
    buscar_ou_404(ticket_id)
    del tickets[ticket_id]
    logger.info("Chamado %s removido", ticket_id)


# Permite rodar também com "python main.py", respeitando a porta do APP_PORT
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=APP_PORT)
