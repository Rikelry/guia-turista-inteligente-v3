import { useState, type FormEvent } from "react";
import type { RoteiroResponse } from "../types/schemas.ts";

type Canal = "email" | "whatsapp";

export interface BotoesControleViagemProps {
  roteiro: RoteiroResponse;
  nomeUsuario?: string | null;
  onEnviar: (
    roteiroId: string,
    canal: Canal,
    destinatario: string,
    nomeDestinatario?: string,
  ) => Promise<boolean>;
  onExcluir: (roteiroId: string) => void;
}

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

function validarDestinatario(canal: Canal, valor: string): string | null {
  const limpo = valor.trim();
  if (canal === "email") {
    return EMAIL_RE.test(limpo) ? null : "Informe um e-mail válido.";
  }
  const digitos = limpo.replace(/\D/g, "");
  return digitos.length >= 10 && digitos.length <= 15
    ? null
    : "Informe o número com DDD (ex.: 86 99999-0000).";
}

export function BotoesControleViagem({
  roteiro,
  nomeUsuario,
  onEnviar,
  onExcluir,
}: BotoesControleViagemProps) {
  const [canalAberto, setCanalAberto] = useState<Canal | null>(null);
  const [destinatario, setDestinatario] = useState("");
  const [nome, setNome] = useState(nomeUsuario ?? "");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const origemParam = encodeURIComponent(`${roteiro.origem.cidade}, ${roteiro.origem.uf}, Brasil`);
  const destinoParam = encodeURIComponent(
    `${roteiro.destino.cidade}, ${roteiro.destino.uf}, Brasil`,
  );
  const googleMapsUrl = `https://www.google.com/maps/dir/?api=1&origin=${origemParam}&destination=${destinoParam}&travelmode=driving`;

  const abrir = (canal: Canal): void => {
    setCanalAberto((atual) => (atual === canal ? null : canal));
    setDestinatario("");
    setErro(null);
  };

  const enviar = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    if (!canalAberto || enviando) return;
    const problema = validarDestinatario(canalAberto, destinatario);
    if (problema) {
      setErro(problema);
      return;
    }
    setEnviando(true);
    const ok = await onEnviar(
      roteiro.id,
      canalAberto,
      destinatario.trim(),
      nome.trim() || undefined,
    );
    setEnviando(false);
    if (ok) {
      setCanalAberto(null);
      setDestinatario("");
    }
  };

  return (
    <div className="trip-actions">
      <div className="trip-actions-bar" role="toolbar" aria-label="Ações rápidas do roteiro">
        <a
          href={googleMapsUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="action-pill action-pill-maps"
        >
          <span aria-hidden="true">🗺️</span> Abrir no Maps
        </a>

        <button
          type="button"
          className="action-pill action-pill-email"
          aria-expanded={canalAberto === "email"}
          aria-controls="painel-envio-roteiro"
          onClick={() => abrir("email")}
        >
          <span aria-hidden="true">📧</span> Enviar por e-mail
        </button>

        <button
          type="button"
          className="action-pill action-pill-whatsapp"
          aria-expanded={canalAberto === "whatsapp"}
          aria-controls="painel-envio-roteiro"
          onClick={() => abrir("whatsapp")}
        >
          <span aria-hidden="true">💬</span> Enviar por WhatsApp
        </button>

        <button
          type="button"
          className="action-pill action-pill-print"
          onClick={() => window.print()}
        >
          <span aria-hidden="true">🖨️</span> Imprimir
        </button>

        <button
          type="button"
          className="action-pill action-pill-delete"
          onClick={() => onExcluir(roteiro.id)}
        >
          <span aria-hidden="true">🗑️</span> Excluir
        </button>
      </div>

      {canalAberto && (
        <form
          id="painel-envio-roteiro"
          className="send-panel"
          onSubmit={(e) => void enviar(e)}
          noValidate
          aria-label={
            canalAberto === "email" ? "Enviar roteiro por e-mail" : "Enviar roteiro por WhatsApp"
          }
        >
          <p className="send-panel-hint">
            {canalAberto === "email"
              ? "Você recebe o roteiro completo em HTML, com o arquivo GPX em anexo para o GPS."
              : "Você recebe um resumo do roteiro no WhatsApp, com rota, clima e atrativos."}
          </p>
          <div className="send-panel-fields">
            <label className="send-field">
              <span>{canalAberto === "email" ? "E-mail" : "WhatsApp (com DDD)"}</span>
              <input
                type={canalAberto === "email" ? "email" : "tel"}
                inputMode={canalAberto === "email" ? "email" : "tel"}
                autoComplete={canalAberto === "email" ? "email" : "tel"}
                placeholder={canalAberto === "email" ? "voce@exemplo.com" : "86 99999-0000"}
                value={destinatario}
                onChange={(e) => {
                  setDestinatario(e.target.value);
                  setErro(null);
                }}
                aria-invalid={erro !== null}
                aria-describedby={erro ? "erro-envio-roteiro" : undefined}
                required
              />
            </label>
            <label className="send-field">
              <span>Seu nome (opcional)</span>
              <input
                type="text"
                autoComplete="name"
                maxLength={80}
                value={nome}
                onChange={(e) => setNome(e.target.value)}
              />
            </label>
          </div>
          {erro && (
            <p id="erro-envio-roteiro" className="send-panel-error" role="alert">
              {erro}
            </p>
          )}
          <div className="send-panel-actions">
            <button type="submit" className="btn-send-trip" disabled={enviando}>
              {enviando ? "Agendando envio…" : "Enviar roteiro"}
            </button>
            <button type="button" className="btn-send-cancel" onClick={() => setCanalAberto(null)}>
              Cancelar
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
