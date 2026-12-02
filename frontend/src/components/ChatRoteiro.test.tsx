import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vite-plus/test";
import { ChatRoteiro } from "./ChatRoteiro.tsx";

describe("ChatRoteiro", () => {
  it("envia o histórico com o contexto do destino e mostra a resposta da IA", async () => {
    const user = userEvent.setup();
    const onEnviarMensagem = vi.fn().mockResolvedValue({
      resposta: "Day 1: Parque Nacional de Sete Cidades.",
      idioma: "en",
      fallback: false,
    });
    render(
      <ChatRoteiro
        idioma="en"
        destino="Piripiri - PI"
        diasEstadia={2}
        onEnviarMensagem={onEnviarMensagem}
      />,
    );

    expect(screen.getByText(/English/)).toBeInTheDocument();
    await user.type(screen.getByLabelText("Mensagem para a IA"), "Relaxed trip with kids");
    await user.click(screen.getByRole("button", { name: "Enviar" }));

    expect(onEnviarMensagem).toHaveBeenCalledWith(
      [{ papel: "usuario", texto: "Relaxed trip with kids" }],
      { destino: "Piripiri - PI", dias_estadia: 2 },
    );
    expect(await screen.findByText("Day 1: Parque Nacional de Sete Cidades.")).toBeInTheDocument();
  });

  it("degrada com mensagem amigável quando a API falha", async () => {
    const user = userEvent.setup();
    const onEnviarMensagem = vi.fn().mockRejectedValue(new Error("500"));
    render(<ChatRoteiro idioma="pt-BR" onEnviarMensagem={onEnviarMensagem} />);

    await user.click(screen.getByRole("button", { name: /roteiro tranquilo em família/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Não consegui responder agora/);
    expect(screen.queryByText(/500/)).not.toBeInTheDocument();
  });
});
