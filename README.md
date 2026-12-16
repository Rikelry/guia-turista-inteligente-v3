# Guia do Turista Inteligente · V3 com n8n

Planejador de viagens rodoviárias no Brasil (FastAPI + React 19) conectado ao **n8n** numa
**Arquitetura Orientada a Eventos**. O FastAPI publica eventos em webhooks do n8n a partir de
`BackgroundTasks`, e o n8n cuida da entrega ao usuário (e-mail e WhatsApp), dos alertas da equipe
(Telegram) e da operação via ChatOps.

```mermaid
flowchart LR
  SPA[React SPA] -- REST + Accept-Language --> API[FastAPI]
  API -- BackgroundTasks --> E1((turismo-despachar-roteiro))
  API -- BackgroundTasks / DLQ --> E2((turismo-dlq))
  E1 --> N3[n8n 03 · Switch por canal] --> RESEND[Resend · e-mail HTML + GPX]
  N3 --> WA[WhatsApp Cloud API]
  E2 --> N1[n8n 01 · alerta Markdown] --> TG[(Telegram da equipe)]
  TG -- /status /uptime /telemetria /testardlq --> N2[n8n 02 · ChatOps]
  N2 -- X-Support-Key --> API
  C((turismo-clima-orientacoes)) --> N4[n8n 04 · Open-Meteo + Gemini]
```

## Funcionalidades

| Requisito da atividade | Onde está |
| --- | --- |
| Ranqueamento regulatório de postos ANP ao longo da rota | `backend/app/services/anp_service.py` (índice espacial em grade, roda fora do event loop) |
| Pop-up do posto só ao clicar no marcador (CNPJ, razão social, avaliação, tempo de autorização, combustíveis) | `frontend/src/components/MapaRota.tsx` |
| Roteiro personalizado por diálogo com a IA (ritmo, acompanhantes, gastronomia) | `POST /api/v1/chat/mensagem` · `ChatRoteiro.tsx` |
| Entrega por E-mail ou WhatsApp via n8n, sem download manual | `POST /api/v1/roteiros/{id}/compartilhar` → `despacho_service.py` → workflow 03 |
| Vários idiomas com `Accept-Language` e nomes de patrimônios preservados | seletor no Header → `services/idioma.ts` → `gemini_service` / `chat_service` |
| Interface pública sem métricas, traces e latências | `TelemetriaCard` removido; nenhuma chave de suporte no bundle |
| Degradação graciosa + falha despachada ao n8n e alerta no Telegram com UUID e stack trace | `mensagemFalhaAmigavel` (SPA) · `incidentes_service.py` · workflow 01 |
| Operação restrita à equipe: bot com Chat ID + `X-Support-Key` | `routers/support.py` · workflow 02 |

### Idiomas

Português, Inglês, Espanhol, Francês, Mandarim, Hindi, Árabe e Russo. O idioma escolhido no
cabeçalho da SPA vai em todas as chamadas como `Accept-Language`. O guia, o chat e o e-mail do
roteiro saem nesse idioma, mas nomes como "Parque Nacional de Sete Cidades" e "Paçoca de carne de
sol" ficam em português. A interface da SPA continua em português.

## Como rodar

### Tudo de uma vez (Docker)

```bash
docker compose up --build   # http://localhost:8000 · Swagger em /docs
```

Sobe o PostgreSQL e uma imagem única com a API e a SPA compilada. As migrations rodam na partida.
Chaves opcionais (Gemini, Google, n8n) são lidas de `backend/.env`.

### 1. Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # preencha GEMINI_API_KEY, N8N_WEBHOOK_URL, N8N_WEBHOOK_SECRET, SUPPORT_API_KEY
docker compose -f ../docker-compose.yml up -d db   # PostgreSQL na porta 5433
alembic upgrade head      # cria as tabelas
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Use `--host 0.0.0.0` para que o n8n rodando no Docker alcance a API em `http://host.docker.internal:8000`.

### 2. Frontend (React 19 + Vite+)

```bash
cd frontend
npm install
cp .env.example .env    # VITE_API_BASE_URL=http://localhost:8000
npm run dev             # http://localhost:5173
```

### 3. n8n

```bash
cp n8n/credenciais.exemplo.json n8n/credenciais.json   # preencha os segredos (o arquivo é ignorado pelo git)
docker compose -f n8n/docker-compose.yml up -d
docker compose -f n8n/docker-compose.yml exec n8n n8n import:credentials --input=/guia-n8n/credenciais.json
docker compose -f n8n/docker-compose.yml exec n8n n8n import:workflow --separate --input=/guia-n8n/workflows
```

Depois, no editor (`http://localhost:5678`):

1. **01 DLQ**: no nó *Configuração*, coloque o Chat ID do grupo da equipe.
2. **02 ChatOps**: no nó *Validar Chat ID*, liste os Chat IDs autorizados e a URL da API.
   O Telegram Trigger exige URL pública HTTPS: defina `N8N_PUBLIC_URL` (ngrok ou Cloudflare Tunnel).
3. **03 Despacho**: no nó *Preparar envio*, defina o remetente verificado no Resend e o Phone
   Number ID do WhatsApp Cloud API. Para usar Gmail, troque o nó do Resend por **Gmail → Send**.
4. Publique (ative) os quatro workflows.

O backend precisa de `N8N_WEBHOOK_URL=http://localhost:5678/webhook` e do mesmo segredo da
credencial *Segredo Webhook* em `N8N_WEBHOOK_SECRET`.

## Workflows (`n8n/workflows/`)

| Arquivo | Fluxo |
| --- | --- |
| `01-turismo-dlq-telegram.json` | Webhook `turismo-dlq` (Header Auth) → Code formata MarkdownV2 → Telegram |
| `02-turismo-chatops-telegram.json` | Telegram Trigger → valida Chat ID → Switch de comandos → HTTP com `X-Support-Key` → resposta no chat |
| `03-turismo-despachar-roteiro.json` | Webhook `turismo-despachar-roteiro` → Switch por canal → Resend (HTML + GPX) ou WhatsApp Cloud API |
| `04-turismo-clima-orientacoes.json` | Webhook → Open-Meteo → avalia chuva e temperatura → Gemini (com regras locais de reserva) |

Os webhooks validam `X-N8N-Webhook-Secret` pela credencial *Header Auth* e respondem 403 sem ele.
O workflow 03 responde só ao fim do fluxo. Se o provedor falhar, o FastAPI recebe o erro e registra
o incidente na DLQ, que dispara o alerta do workflow 01.

### Contrato do evento de despacho

```json
{
  "event_id": "uuid",
  "event_type": "turismo.roteiro.despachar",
  "occurred_at": "2026-12-02T19:55:58Z",
  "request_id": "9f51148d…",
  "source": "guia-turista-api",
  "data": {
    "roteiro_id": "…", "canal": "email", "destinatario": "ana@exemplo.com",
    "idioma": "es", "assunto": "Tu itinerario: Teresina - PI → Piripiri - PI",
    "texto": "resumo para WhatsApp", "html": "<!doctype html>…",
    "anexo": { "nome_arquivo": "roteiro-teresina-piripiri.gpx", "mime_type": "application/gpx+xml", "conteudo_base64": "…" }
  }
}
```

No canal `whatsapp`, `destinatario` chega só com dígitos e DDI (`5586999990000`), sem `html` nem `anexo`.

## Persistência (PostgreSQL)

| Camada | Onde | Papel |
| --- | --- | --- |
| Schemas | `backend/app/schemas/` | Contratos Pydantic: o que entra e sai da API |
| Models | `backend/app/models/` | Tabelas SQLAlchemy: `usuarios` 1 → N `roteiros` |
| Repositório | `backend/app/services/roteiro_repository.py` | Consultas, sempre filtradas pelo dono |
| Migrations | `backend/migrations/` | Histórico do esquema (Alembic) |

Só contas Google são gravadas; visitantes ficam em memória. Sem `DATABASE_URL` (ou `POSTGRES_URL`)
a API volta a usar `static/data/viagens.json`. As sessões de login ficam na memória do processo:
use uma réplica só, e um reinício pede novo login.

## Deploy (Guara Cloud)

1. **PostgreSQL**: no projeto, *New Service → Service Catalog → PostgreSQL*.
2. **Aplicação**: novo serviço Web, método *GitHub (Dockerfile)*, raiz `/`, porta `8000`, 1 réplica.
3. **Variáveis**: `DATABASE_URL` com a URL de conexão do banco, `PORT=8000`, `GOOGLE_CLIENT_ID`,
   `GEMINI_API_KEY` e `SUPPORT_API_KEY`.
4. **Login Google**: no Google Cloud Console, inclua o domínio `https://` do deploy nas origens
   JavaScript autorizadas do Client ID. Sem isso só o modo visitante funciona.
5. Confira `/readyz`: deve mostrar `"banco": "conectado"`.

## Segurança

- Métricas, telemetria e DLQ só respondem com `X-Support-Key` (403 sem ela). A chave nunca vai
  para o frontend: variáveis `VITE_*` acabam no JavaScript público.
- O ChatOps confere o Chat ID no n8n antes de chamar a API.
- O payload do incidente de despacho não leva e-mail nem telefone do usuário, porque vai para o Telegram.
- Segredos ficam só no `.env` do backend e nas credenciais do n8n. Os JSONs dos workflows não têm segredos.

## Testes

```bash
cd backend && .venv/bin/pytest -q        # 274 testes (7 exigem TEST_DATABASE_URL, ver tests/test_banco.py)
cd frontend && npm test && npm run lint  # 26 testes
```

## Evidências

Ficam em [`docs/evidencias/`](docs/evidencias/README.md), com o status de cada item da entrega.
