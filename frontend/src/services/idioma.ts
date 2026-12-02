import { STORAGE_KEYS } from "../config.ts";

export interface OpcaoIdioma {
  codigo: string;
  rotulo: string;
  bandeira: string;
}

// Mesmos códigos aceitos pelo backend (IDIOMAS_SUPORTADOS em gemini_service.py).
export const IDIOMAS: readonly OpcaoIdioma[] = [
  { codigo: "pt-BR", rotulo: "Português", bandeira: "🇧🇷" },
  { codigo: "en", rotulo: "English", bandeira: "🇺🇸" },
  { codigo: "es", rotulo: "Español", bandeira: "🇪🇸" },
  { codigo: "fr", rotulo: "Français", bandeira: "🇫🇷" },
  { codigo: "zh-CN", rotulo: "中文", bandeira: "🇨🇳" },
  { codigo: "hi", rotulo: "हिन्दी", bandeira: "🇮🇳" },
  { codigo: "ar", rotulo: "العربية", bandeira: "🇸🇦" },
  { codigo: "ru", rotulo: "Русский", bandeira: "🇷🇺" },
];

export const IDIOMA_PADRAO = "pt-BR";

function idiomaValido(codigo: string | null | undefined): string | null {
  return IDIOMAS.some((i) => i.codigo === codigo) ? (codigo as string) : null;
}

function idiomaDoNavegador(): string {
  const preferido = typeof navigator !== "undefined" ? navigator.language : "";
  const exato = idiomaValido(preferido);
  if (exato) return exato;
  const base = preferido.split("-")[0]?.toLowerCase();
  return IDIOMAS.find((i) => i.codigo.split("-")[0] === base)?.codigo ?? IDIOMA_PADRAO;
}

function lerSalvo(): string | null {
  try {
    return idiomaValido(window.localStorage.getItem(STORAGE_KEYS.LANGUAGE));
  } catch {
    return null;
  }
}

let idiomaAtual: string = lerSalvo() ?? idiomaDoNavegador();

/** Idioma usado no cabeçalho Accept-Language de todas as chamadas à API. */
export function obterIdiomaAtual(): string {
  return idiomaAtual;
}

export function definirIdiomaAtual(codigo: string): string {
  idiomaAtual = idiomaValido(codigo) ?? IDIOMA_PADRAO;
  try {
    window.localStorage.setItem(STORAGE_KEYS.LANGUAGE, idiomaAtual);
  } catch {
    // Armazenamento indisponível (aba anônima): vale só nesta sessão.
  }
  return idiomaAtual;
}

/** Valor do Accept-Language com o português como alternativa de menor prioridade. */
export function cabecalhoAcceptLanguage(): string {
  return idiomaAtual === IDIOMA_PADRAO ? "pt-BR" : `${idiomaAtual}, pt-BR;q=0.5`;
}
