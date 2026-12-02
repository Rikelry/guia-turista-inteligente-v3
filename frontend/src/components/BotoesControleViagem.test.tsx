import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vite-plus/test";
import type { RoteiroResponse } from "../types/schemas.ts";
import { BotoesControleViagem } from "./BotoesControleViagem.tsx";

const ROTEIRO = {
  id: "roteiro-123",
  origem: { cidade: "Teresina", uf: "PI", nome: "Teresina - PI" },
  destino: { cidade: "Piripiri", uf: "PI", nome: "Piripiri - PI" },
} as unknown as RoteiroResponse;

describe("BotoesControleViagem", () => {
  it("não oferece mais download direto de GPX nem link wa.me", () => {
    render(<BotoesControleViagem roteiro={ROTEIRO} onEnviar={vi.fn()} onExcluir={vi.fn()} />);
    expect(screen.queryByText(/Baixar GPX/i)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Enviar por e-mail/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Enviar por WhatsApp/i })).toBeInTheDocument();
  });

  it("valida o e-mail antes de agendar o envio pelo n8n", async () => {
    const user = userEvent.setup();
    const onEnviar = vi.fn().mockResolvedValue(true);
    render(
      <BotoesControleViagem
        roteiro={ROTEIRO}
        nomeUsuario="Ana"
        onEnviar={onEnviar}
        onExcluir={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: /Enviar por e-mail/i }));
    const campo = screen.getByLabelText("E-mail");
    await user.type(campo, "ana-sem-arroba");
    await user.click(screen.getByRole("button", { name: "Enviar roteiro" }));
    expect(screen.getByRole("alert")).toHaveTextContent(/e-mail válido/i);
    expect(onEnviar).not.toHaveBeenCalled();

    await user.clear(campo);
    await user.type(campo, "ana@exemplo.com");
    await user.click(screen.getByRole("button", { name: "Enviar roteiro" }));
    expect(onEnviar).toHaveBeenCalledWith("roteiro-123", "email", "ana@exemplo.com", "Ana");
    // Painel fecha depois do agendamento.
    expect(screen.queryByLabelText("E-mail")).not.toBeInTheDocument();
  });

  it("envia pelo WhatsApp com número de DDD", async () => {
    const user = userEvent.setup();
    const onEnviar = vi.fn().mockResolvedValue(true);
    render(<BotoesControleViagem roteiro={ROTEIRO} onEnviar={onEnviar} onExcluir={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: /Enviar por WhatsApp/i }));
    await user.type(screen.getByLabelText(/WhatsApp \(com DDD\)/i), "86 99999-0000");
    await user.click(screen.getByRole("button", { name: "Enviar roteiro" }));
    expect(onEnviar).toHaveBeenCalledWith("roteiro-123", "whatsapp", "86 99999-0000", undefined);
  });
});
