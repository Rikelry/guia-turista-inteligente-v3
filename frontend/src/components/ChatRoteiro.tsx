import { useEffect, useRef, useState, type FormEvent } from "react";
import { IDIOMAS } from "../services/idioma.ts";
import type { ChatMensagem, ChatResponse } from "../types/schemas.ts";

export interface ChatRoteiroProps {
  idioma: string;
  destino?: string | undefined;
  diasEstadia?: number | undefined;
  onEnviarMensagem: (
    mensagens: ChatMensagem[],
    contexto: { destino?: string; dias_estadia?: number },
  ) => Promise<ChatResponse>;
}

const SUGESTOES = [
  "Quero um roteiro tranquilo em família",
  "Viagem a dois com foco em gastronomia",
  "Tenho restrição alimentar: sou vegetariano",
];

export function ChatRoteiro({ idioma, destino, diasEstadia, onEnviarMensagem }: ChatRoteiroProps) {
  const [mensagens, setMensagens] = useState<ChatMensagem[]>([]);
  const [texto, setTexto] = useState("");
  const [aguardando, setAguardando] = useState(false);
  const [falhou, setFalhou] = useState(false);
  const listaRef = useRef<HTMLOListElement | null>(null);

  const rotuloIdioma = IDIOMAS.find((i) => i.codigo === idioma);

  useEffect(() => {
    const lista = listaRef.current;
    if (lista) lista.scrollTop = lista.scrollHeight;
  }, [mensagens, aguardando]);

  const enviar = async (conteudo: string): Promise<void> => {
    const limpo = conteudo.trim();
    if (!limpo || aguardando) return;
    const historico: ChatMensagem[] = [...mensagens, { papel: "usuario", texto: limpo }];
    setMensagens(historico);
    setTexto("");
    setAguardando(true);
    setFalhou(false);
    try {
      const contexto = {
        ...(destino ? { destino } : {}),
        ...(diasEstadia ? { dias_estadia: diasEstadia } : {}),
      };
      // O backend aceita até 30 mensagens: mantém só o fim da conversa.
      const res = await onEnviarMensagem(historico.slice(-29), contexto);
      setMensagens((prev) => [...prev, { papel: "assistente", texto: res.resposta }]);
    } catch {
      setFalhou(true);
    } finally {
      setAguardando(false);
    }
  };

  const aoEnviar = (event: FormEvent<HTMLFormElement>): void => {
    event.preventDefault();
    void enviar(texto);
  };

  return (
    <section className="card chat-card" aria-labelledby="chat-titulo">
      <div className="chat-head">
        <div>
          <h2 id="chat-titulo" className="section-title">
            💬 Monte seu roteiro com a IA
          </h2>
          <p className="chat-subtitle">
            Conte seu ritmo, quem vai com você e o que gosta de comer.
            {destino ? ` Destino: ${destino}.` : ""}
          </p>
        </div>
        {rotuloIdioma && (
          <span className="chat-lang-badge" title="Idioma das respostas da IA">
            {rotuloIdioma.bandeira} {rotuloIdioma.rotulo}
          </span>
        )}
      </div>

      <ol className="chat-messages" ref={listaRef} aria-live="polite" aria-busy={aguardando}>
        {mensagens.length === 0 && (
          <li className="chat-empty">
            <p>Experimente começar com:</p>
            <div className="chat-suggestions">
              {SUGESTOES.map((s) => (
                <button key={s} type="button" className="chat-chip" onClick={() => void enviar(s)}>
                  {s}
                </button>
              ))}
            </div>
          </li>
        )}
        {mensagens.map((m, i) => (
          <li
            key={i}
            className={`chat-bubble ${m.papel === "usuario" ? "is-user" : "is-assistant"}`}
            dir="auto"
          >
            <span className="visually-hidden">
              {m.papel === "usuario" ? "Você disse:" : "Assistente respondeu:"}
            </span>
            {m.texto}
          </li>
        ))}
        {aguardando && (
          <li className="chat-bubble is-assistant chat-typing" aria-label="A IA está escrevendo">
            <span />
            <span />
            <span />
          </li>
        )}
      </ol>

      {falhou && (
        <p className="chat-error" role="alert">
          Não consegui responder agora. Tente enviar de novo em instantes.
        </p>
      )}

      <form className="chat-form" onSubmit={aoEnviar}>
        <label htmlFor="chat-input" className="visually-hidden">
          Mensagem para a IA
        </label>
        <input
          id="chat-input"
          type="text"
          dir="auto"
          maxLength={2000}
          placeholder="Escreva sua mensagem…"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          disabled={aguardando}
        />
        <button type="submit" className="chat-send" disabled={aguardando || !texto.trim()}>
          Enviar
        </button>
      </form>
    </section>
  );
}
