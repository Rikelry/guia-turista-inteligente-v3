# Evidências da entrega

As evidências marcadas com ✅ foram geradas em 02/12/2026 com o sistema rodando localmente:
FastAPI, a SPA e um n8n 3.4.2 em Docker com os 4 workflows de `n8n/workflows/` importados e ativos.
As credenciais desse ambiente eram de teste. Por isso os provedores externos (Telegram, Resend,
WhatsApp e Gemini) recusaram a autenticação no último nó, e tudo até ali rodou de verdade.

Os itens ⏳ precisam de contas reais da equipe (bot do Telegram, Resend ou Gmail, WhatsApp Cloud API
e chave do Gemini). Salve os prints nesta pasta com os nomes indicados.

| # | Entregável | Arquivo | Status |
| --- | --- | --- | --- |
| 1 | Workflows ativos no n8n | `01-workflows-ativos-n8n.png` | ⏳ print da lista de workflows publicados. Validação local em `08-execucoes-n8n.txt` |
| 2 | Alerta de incidente da DLQ no Telegram | `02-alerta-dlq-telegram.png` | ⏳ print do chat. O texto real gerado está em `02-alerta-dlq-telegram.preview.md` |
| 3 | Resposta de comando ChatOps no Telegram | `03-chatops-telegram.png` | ⏳ enviar `/status` e `/telemetria` ao bot |
| 4 | Pop-up de posto ANP no mapa | `04-popup-posto-anp-mapa.png` | ✅ Teresina → Piripiri (BR-343), dados reais da API da ANP |
| 5 | Diálogo multilíngue no chat | `05-chat-multilingue-gemini.png` | ✅ em inglês, no modo de contingência (sem `GEMINI_API_KEY`). ⏳ refazer com a chave para mostrar a resposta do Gemini |
| 6 | Roteiro entregue por e-mail ou WhatsApp | `06a-envio-roteiro-painel.png`, `06b-email-transacional-html.png` | ✅ painel de envio e o HTML real que chegou ao n8n (em espanhol). ⏳ print da caixa de entrada |
| 7 | Logs do FastAPI com BackgroundTasks | `07-logs-fastapi-backgroundtasks.log` | ✅ despacho iniciado → n8n → falha → DLQ → `turismo-dlq` |
| — | Interface pública sem métricas | `00-dashboard-interface-publica.png` | ✅ sem painel de telemetria; chat e envio no lugar |

## O que os arquivos mostram

- **`07-logs-fastapi-backgroundtasks.log`**: cada envio gera `BackgroundTasks: despacho do roteiro
  iniciado` depois do HTTP 202 e publica em `turismo-despachar-roteiro`. Quando o provedor falha,
  aparece `falha no despacho ... Encaminhando para a DLQ` e a publicação em `turismo-dlq`, com o
  mesmo `request_id` do começo ao fim.
- **`08-execucoes-n8n.txt`**: a sequência de nós de cada execução. O Switch levou o e-mail para o
  Resend e o WhatsApp para a Cloud API, e o workflow de clima completou com a previsão real do
  Open-Meteo.
- **`06b-email-transacional-html.png`**: o e-mail saiu em espanhol (`Accept-Language: es`) e
  manteve em português os nomes "Parque Nacional de Sete Cidades", "Açude Caldeirão" e
  "Paçoca de carne de sol".

## Como reproduzir

Siga a seção **Como rodar** do [README principal](../../README.md). Depois:

```bash
# Alerta da DLQ (item 2), sem esperar uma falha real:
curl -X POST http://localhost:8000/api/v1/suporte/testardlq -H "X-Support-Key: $SUPPORT_API_KEY"

# Orientações de clima (workflow 04):
curl -X POST http://localhost:5678/webhook/turismo-clima-orientacoes \
  -H "X-N8N-Webhook-Secret: $N8N_WEBHOOK_SECRET" -H "Content-Type: application/json" \
  -d '{"cidade":"Piripiri - PI","lat":-4.27,"lon":-41.78,"dias":3,"idioma":"en"}'
```
