import { useCallback, useEffect, useState } from "react";
import { definirIdiomaAtual, obterIdiomaAtual } from "../services/idioma.ts";

export function useIdioma(): { idioma: string; alterarIdioma: (codigo: string) => void } {
  const [idioma, setIdioma] = useState<string>(() => obterIdiomaAtual());

  useEffect(() => {
    // Ajuda leitores de tela e a hifenização do conteúdo gerado pela IA.
    document.documentElement.lang = idioma;
  }, [idioma]);

  const alterarIdioma = useCallback((codigo: string) => {
    setIdioma(definirIdiomaAtual(codigo));
  }, []);

  return { idioma, alterarIdioma };
}
