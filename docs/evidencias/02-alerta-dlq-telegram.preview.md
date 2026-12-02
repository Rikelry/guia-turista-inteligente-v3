<!-- Texto MarkdownV2 gerado pelo nó 'Formatar alerta' (execução #4) -->
🚨 *Incidente na DLQ · Guia do Turista*

*Tipo:* turismo\.roteiro\.despachar
*Status:* pending
*Incidente:* `be514f95-d1d6-4e4c-9b89-3352b0c668aa`
*Rastreio \(request\_id\):* `9f51148ddcef4b05b3d2a0bcd64f462a`
*Ocorrido em:* 02/12/2026, 16:55:58

*Erro:* Server error '500 Internal Server Error' for url 'http://127\.0\.0\.1:5679/webhook/turismo\-despachar\-roteiro'
For more information check: https://developer\.mozilla\.org/en\-US/docs/Web/HTTP/Status/500

*Stack trace:*
```
Traceback (most recent call last):
  File "backend/app/services/despacho_service.py", line 222, in despachar_roteiro
    await enviar_evento(client, WEBHOOK_DESPACHO, evento)
  File "backend/app/services/n8n_service.py", line 88, in enviar_evento
    resposta.raise_for_status()
    ~~~~~~~~~~~~~~~~~~~~~~~~~^^
  File "backend/.venv/lib/python3.14/site-packages/httpx/_models.py", line 829, in raise_for_status
    raise HTTPStatusError(message, request=request, response=self)
httpx.HTTPStatusError: Server error '500 Internal Server Error' for url 'http://127.0.0.1:5679/webhook/turismo-despachar-roteiro'
For more information check: https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/500
```
