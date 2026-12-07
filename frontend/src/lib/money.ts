// Todo valor em dinheiro é um inteiro em centavos (ADR-001). Nada aqui divide
// por 100 em ponto flutuante: reais e centavos saem de divisão inteira.

// Teto do campo de valor: R$ 999.999.999,99. Fica bem abaixo do limite de
// inteiros seguros do JavaScript e do INTEGER do banco.
export const MAX_CENTS = 99_999_999_999

function split(cents: number): { sign: string; reais: string; centavos: string } {
  const abs = Math.abs(cents)
  return {
    sign: cents < 0 ? '-' : '',
    reais: Math.floor(abs / 100).toLocaleString('pt-BR'),
    centavos: String(abs % 100).padStart(2, '0'),
  }
}

/** 123456 -> "1.234,56" */
export function formatNumber(cents: number): string {
  const { sign, reais, centavos } = split(cents)
  return `${sign}${reais},${centavos}`
}

/** 123456 -> "R$ 1.234,56"; -500 -> "-R$ 5,00" */
export function formatBRL(cents: number): string {
  const { sign, reais, centavos } = split(cents)
  return `${sign}R$ ${reais},${centavos}`
}

/**
 * Campo de valor "estilo caixa eletrônico": cada dígito digitado entra pela
 * direita (digitar 1 0 5 0 resulta em 10,50). Ignora tudo que não é dígito.
 */
export function digitsToCents(text: string): number {
  const digits = text.replace(/\D/g, '').replace(/^0+/, '')
  if (digits === '') return 0
  return Math.min(Number(digits.slice(0, 12)), MAX_CENTS)
}

/** Lê "10,50", "1.234,5" ou "12" como centavos; devolve null se for inválido. */
export function parseMoneyToCents(text: string): number | null {
  const clean = text.trim().replace(/^R\$\s*/, '').replace(/\./g, '')
  const match = /^(\d+)(?:,(\d{1,2}))?$/.exec(clean)
  if (!match) return null
  const reais = Number(match[1])
  const centavos = Number((match[2] ?? '').padEnd(2, '0') || '0')
  const total = reais * 100 + centavos
  return total <= MAX_CENTS ? total : null
}
