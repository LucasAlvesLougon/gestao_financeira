import { describe, expect, it } from 'vitest'
import { MAX_CENTS, digitsToCents, formatBRL, formatNumber, parseMoneyToCents } from './money'

describe('formatBRL', () => {
  it('formata centavos sem usar ponto flutuante', () => {
    expect(formatBRL(0)).toBe('R$ 0,00')
    expect(formatBRL(5)).toBe('R$ 0,05')
    expect(formatBRL(1050)).toBe('R$ 10,50')
    expect(formatBRL(123_456)).toBe('R$ 1.234,56')
    expect(formatBRL(100_000_000)).toBe('R$ 1.000.000,00')
  })

  it('mostra o sinal antes do símbolo', () => {
    expect(formatBRL(-500)).toBe('-R$ 5,00')
    expect(formatBRL(-1)).toBe('-R$ 0,01')
  })

  it('formatNumber não traz o símbolo da moeda', () => {
    expect(formatNumber(123_456)).toBe('1.234,56')
  })
})

describe('digitsToCents', () => {
  it('cada dígito entra pela direita', () => {
    expect(digitsToCents('1')).toBe(1)
    expect(digitsToCents('10')).toBe(10)
    expect(digitsToCents('1050')).toBe(1050)
  })

  it('aceita o texto já formatado e ignora o que não é dígito', () => {
    expect(digitsToCents('10,50')).toBe(1050)
    expect(digitsToCents('1.234,56')).toBe(123_456)
    expect(digitsToCents('abc')).toBe(0)
    expect(digitsToCents('')).toBe(0)
    expect(digitsToCents('0005')).toBe(5)
  })

  it('respeita o teto do campo', () => {
    expect(digitsToCents('9'.repeat(20))).toBe(MAX_CENTS)
  })
})

describe('parseMoneyToCents', () => {
  it('lê valores em reais como centavos inteiros', () => {
    expect(parseMoneyToCents('10,50')).toBe(1050)
    expect(parseMoneyToCents('10,5')).toBe(1050)
    expect(parseMoneyToCents('12')).toBe(1200)
    expect(parseMoneyToCents('1.234,56')).toBe(123_456)
    expect(parseMoneyToCents('R$ 0,99')).toBe(99)
  })

  it('não perde centavos onde o float perderia', () => {
    // 0,1 + 0,2 em float dá 0.30000000000000004
    expect((parseMoneyToCents('0,10') ?? 0) + (parseMoneyToCents('0,20') ?? 0)).toBe(30)
    expect(parseMoneyToCents('19,99')).toBe(1999)
    expect(parseMoneyToCents('1,15')).toBe(115)
  })

  it('rejeita texto inválido', () => {
    expect(parseMoneyToCents('')).toBeNull()
    expect(parseMoneyToCents('abc')).toBeNull()
    expect(parseMoneyToCents('10,505')).toBeNull()
    expect(parseMoneyToCents('-5')).toBeNull()
    expect(parseMoneyToCents('9999999999999')).toBeNull()
  })
})
