# TicketFlow

API de help desk para abertura e acompanhamento de chamados de TI. Projeto final da disciplina de DevOps.

A API permite abrir um chamado, consultar, avançar o status (aberto → em andamento → resolvido → fechado) e remover. Os dados ficam em memória, então são perdidos quando a aplicação reinicia.

## Integrantes

- Luís Eduardo Santos Trindade
- João Pedro Ferreira de Araújo

## Tecnologias

| Para quê | Ferramenta |
|---|---|
| Aplicação | Python 3.12, FastAPI, Uvicorn, Pydantic |
| Testes | pytest, httpx (TestClient do FastAPI) |
| Empacotamento | Docker, Docker Compose |
| Pipeline | GitHub Actions |
| Registro de imagens | GitHub Container Registry (GHCR) |
| Segurança | pip-audit (dependências), Trivy (imagem) |

## Requisitos de infraestrutura

- Git
- Docker e Docker Compose
- Python 3.12 (somente para rodar sem Docker)

## Como executar

Nas três formas a API fica em http://localhost:8000.

### 1. Docker Compose com a imagem do GHCR (recomendado)

```bash
git clone https://github.com/LuisEduardoTrSa/ticketflow-api-prjt.git
cd ticketflow-api-prjt
cp .env.example .env
docker compose up -d
```

O Compose baixa a imagem publicada pelo pipeline. Não precisa de Python instalado.

### 2. Docker Compose construindo a imagem localmente

```bash
cp .env.example .env
docker compose up -d --build
```

### 3. Python local, sem Docker

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app
```

### Variáveis de ambiente

| Variável | Padrão | Função |
|---|---|---|
| `APP_VERSION` | `1.1.0` | Versão informada no `/health` |
| `LOG_LEVEL` | `INFO` | Nível dos logs |
| `APP_PORT` | `8000` | Porta publicada no computador |
| `IMAGE_TAG` | `latest` | Versão da imagem usada pelo Compose |

## Como testar a API

O jeito mais fácil é o Swagger, em http://localhost:8000/docs, que permite chamar todos os endpoints pelo navegador.

Pelo terminal, com curl (no Windows, use o Git Bash):

```bash
# Verificar se a API está no ar
curl http://localhost:8000/health

# Abrir um chamado
curl -X POST http://localhost:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{"titulo": "Impressora parada", "descricao": "Sem imprimir desde ontem", "solicitante": "Maria", "prioridade": "alta"}'

# Listar todos os chamados
curl http://localhost:8000/tickets

# Listar só os chamados abertos
curl "http://localhost:8000/tickets?status=aberto"

# Buscar o chamado 1
curl http://localhost:8000/tickets/1

# Avançar o status do chamado 1
curl -X PATCH http://localhost:8000/tickets/1/status \
  -H "Content-Type: application/json" \
  -d '{"status": "em_andamento"}'

# Remover o chamado 1
curl -X DELETE http://localhost:8000/tickets/1
```

Regras de negócio:

1. O título é obrigatório e precisa ter no mínimo 5 caracteres (senão, 422).
2. A prioridade só aceita `baixa`, `media` ou `alta` (senão, 422).
3. O status segue a ordem `aberto` → `em_andamento` → `resolvido` → `fechado`, sem pular etapas (senão, 400).
4. Chamado `fechado` não muda mais de status (400).

## Estratégia de branches

Usamos GitHub Flow:

- A `main` é protegida e só recebe alterações por Pull Request.
- Cada alteração nasce em uma branch curta: `feature/*`, `fix/*`, `test/*` ou `docs/*`.
- Os commits seguem o padrão Conventional Commits em português, por exemplo `feat: adiciona estrutura inicial da API de chamados`.
- O pipeline roda em todo Pull Request, antes do merge.

## Pipeline

O arquivo é [.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml). Ele roda em push na `main`, em Pull Request para a `main` e em tags `v*`.

```
        job "ci"                          job "docker"                 fora do pipeline
(todo push e Pull Request)        (só push na main ou tag v*)
┌───────────┐   ┌───────────┐     ┌──────────────────────┐     ┌─────────────────────┐
│   BUILD   │ → │   TESTE   │  →  │       ENTREGA        │  →  │     IMPLANTAÇÃO     │
└───────────┘   └───────────┘     └──────────────────────┘     └─────────────────────┘
 Instalar        Testes            Build e publicação da        docker compose up -d
 dependências    (pytest)          imagem no GHCR               no servidor
 Compilar        Auditoria de      Scan de segurança da
                 segurança         imagem (Trivy)
                 (pip-audit)
```

- **Build:** instala as dependências e compila o `main.py`. Pega erro de sintaxe e dependência quebrada.
- **Teste:** roda os testes automatizados e a auditoria das dependências. Se qualquer um falhar, o pipeline para aqui.
- **Entrega:** só acontece se o job `ci` passar. Constrói a imagem Docker, publica no GHCR e escaneia com o Trivy. O resultado é um artefato pronto para ser implantado.
- **Implantação:** é colocar esse artefato para rodar. Neste projeto ela é manual: quem opera o servidor executa `docker compose up -d` escolhendo a versão. O pipeline entrega a imagem, mas não implanta sozinho.

## Testes automatizados

Os testes ficam em [tests/test_main.py](tests/test_main.py). Para rodar:

```bash
python -m pytest -v
```

| # | Caso | Resultado esperado |
|---|---|---|
| 1 | `GET /health` | 200 e `status` igual a `ok` |
| 2 | Criar chamado válido | 201 e status inicial `aberto` |
| 3 | Criar chamado com título curto | 422 |
| 4 | Criar chamado com prioridade inválida | 422 |
| 5 | Buscar id que não existe | 404 |
| 6 | Percorrer o fluxo de status na ordem | 200 em cada etapa |
| 7 | Mudar o status de um chamado fechado | 400 |
| 8 | Pular uma etapa do fluxo | 400 |
| 9 | Listar com filtro `?status=` | 200 e só os chamados do status pedido |
| 10 | Remover chamado | 204, e depois 404 ao buscar |

Uma fixture limpa o armazenamento antes de cada teste, para um teste não interferir no outro.

## Artefato

O artefato do projeto é a imagem Docker publicada no GHCR:

```
ghcr.io/luiseduardotrsa/ticketflow-api-prjt
```

Ela aparece na aba **Packages** do repositório. As tags são geradas pelo pipeline:

| Tag | Quando é gerada | Para que serve |
|---|---|---|
| `latest` | Push na `main` e tags de versão | Versão mais recente |
| `sha-<commit>` | Toda publicação | Identifica o commit exato que gerou a imagem |
| `v1.0.0`, `v1.1.0`... | Quando uma tag `v*` é criada no Git | Versão de release, usada no rollback |

Para rodar direto a partir do artefato, sem clonar o repositório:

```bash
docker run -d -p 8000:8000 ghcr.io/luiseduardotrsa/ticketflow-api-prjt:latest
```

## Implantação, atualização e rollback

A versão implantada é escolhida pela variável `IMAGE_TAG`.

```bash
# Implantar uma versão específica
IMAGE_TAG=v1.0.0 docker compose up -d

# Atualizar para uma versão nova
IMAGE_TAG=v1.1.0 docker compose up -d

# Rollback: voltar para a versão anterior
IMAGE_TAG=v1.0.0 docker compose up -d
```

No PowerShell, defina a variável antes: `$env:IMAGE_TAG="v1.0.0"; docker compose up -d`.

O Compose troca o container pela imagem pedida. Para conferir qual versão está no ar:

```bash
docker compose ps
curl http://localhost:8000/health
```

Para atualizar a `latest` já baixada, rode `docker compose pull` antes do `up`.

O campo `versao` do `/health` vem do `APP_VERSION` do `.env`. Para cada imagem informar a própria versão, remova essa linha do `.env`. A tag realmente em uso aparece no `docker compose ps`.

## Segurança

| Medida | Como protege |
|---|---|
| `GITHUB_TOKEN` | O login no GHCR usa o token temporário que o próprio GitHub Actions gera a cada execução. Nenhuma senha fica no repositório. |
| `.env` fora do repositório | O `.env` está no `.gitignore`. O repositório só tem o `.env.example`, sem dados sensíveis. |
| Usuário não-root | O container roda como `appuser`. Se a aplicação for comprometida, o invasor não tem permissão de administrador dentro do container. |
| pip-audit | Compara as dependências do `requirements.txt` com a base de vulnerabilidades conhecidas. Se achar alguma, quebra o pipeline. |
| Trivy | Escaneia a imagem publicada (sistema e bibliotecas) e lista vulnerabilidades CRITICAL e HIGH no log do pipeline. Está configurado para só reportar. |
| Branch protegida | Nada entra na `main` sem Pull Request. |

## Monitoramento

- **`/health`:** responde `{"status": "ok", "versao": "...", "total_chamados": 0}` enquanto a API está no ar.
- **Healthcheck do Docker:** o container consulta o `/health` a cada 30 segundos. O resultado aparece na coluna STATUS do `docker compose ps` como `healthy` ou `unhealthy`.
- **Logs:** `docker compose logs -f` mostra os logs em tempo real, no formato `data | nível | mensagem`. Cada requisição gera uma linha com método, rota, status e tempo.

```
2026-12-08 23:41:48,415 | INFO | GET /health -> 200 (0.6 ms)
2026-12-08 23:42:10,120 | INFO | Chamado 1 criado (prioridade alta)
2026-12-08 23:42:31,907 | WARNING | Chamado 1 está fechado e não pode mudar de status
```

Como identificar uma falha depois de implantar:

1. `docker compose ps`: o container aparece como `unhealthy` ou reiniciando.
2. `curl http://localhost:8000/health`: não responde, ou responde com a versão errada.
3. `docker compose logs -f`: procurar linhas `WARNING` e `ERROR`.
4. Se a versão nova estiver com problema, fazer o rollback com `IMAGE_TAG` da versão anterior.

## Evidências

| Evidência | Link |
|---|---|
| Pipeline com falha no Pull Request (teste 7 quebrou) | https://github.com/LuisEduardoTrSa/ticketflow-api-prjt/actions/runs/48193607723 |
| Pipeline com falha na `main` (imagem não foi publicada) | https://github.com/LuisEduardoTrSa/ticketflow-api-prjt/actions/runs/48196145440 |
| Pipeline com sucesso após a correção | https://github.com/LuisEduardoTrSa/ticketflow-api-prjt/actions/runs/48198557300 |
| Pull Request que introduziu a falha | https://github.com/LuisEduardoTrSa/ticketflow-api-prjt/pull/5 |
| Pull Request da correção | https://github.com/LuisEduardoTrSa/ticketflow-api-prjt/pull/6 |
| Pipeline da release v1.0.0 | https://github.com/LuisEduardoTrSa/ticketflow-api-prjt/actions/runs/48202754179 |
| Pipeline da release v1.1.0 | https://github.com/LuisEduardoTrSa/ticketflow-api-prjt/actions/runs/48203600101 |

### A falha controlada

- **Causa:** o commit `feat: permite reabrir chamado fechado` removeu a regra 4, permitindo que um chamado fechado voltasse para aberto.
- **Como foi identificada:** o teste 7 falhou na etapa "Testes" do pipeline com `assert 200 == 400`. A API aceitou a mudança (200) quando deveria recusar (400).
- **Efeito:** o job `ci` falhou e o job `docker` não rodou, então nenhuma imagem com o defeito foi publicada no GHCR.
- **Correção:** o commit `fix: impede alteração de status em chamado fechado` restaurou a regra e o pipeline voltou a passar.
