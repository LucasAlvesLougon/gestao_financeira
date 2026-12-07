// Datas trafegam como texto AAAA-MM-DD. Nunca passam por `new Date("AAAA-MM-DD")`
// nem por toISOString(), que interpretam em UTC e erram o dia no fuso do Brasil.

const pad = (n: number) => String(n).padStart(2, '0')

export function toISODate(year: number, month: number, day: number): string {
  return `${year}-${pad(month)}-${pad(day)}`
}

/** Data de hoje no fuso local. */
export function todayISO(now: Date = new Date()): string {
  return toISODate(now.getFullYear(), now.getMonth() + 1, now.getDate())
}

export interface YearMonth {
  year: number
  month: number // 1 a 12
}

export function currentMonth(now: Date = new Date()): YearMonth {
  return { year: now.getFullYear(), month: now.getMonth() + 1 }
}

export function shiftMonth({ year, month }: YearMonth, delta: number): YearMonth {
  const index = year * 12 + (month - 1) + delta
  return { year: Math.floor(index / 12), month: (index % 12) + 1 }
}

/** Primeiro e último dia do mês. */
export function monthRange({ year, month }: YearMonth): { start: string; end: string } {
  const lastDay = new Date(year, month, 0).getDate()
  return { start: toISODate(year, month, 1), end: toISODate(year, month, lastDay) }
}

/** "2026-12-03" -> "03/12/2026" */
export function formatDateBR(iso: string): string {
  const [year, month, day] = iso.split('-')
  return `${day}/${month}/${year}`
}

/** { 2026, 12 } -> "dezembro de 2026" */
export function monthLabel({ year, month }: YearMonth): string {
  return new Date(year, month - 1, 1).toLocaleDateString('pt-BR', {
    month: 'long',
    year: 'numeric',
  })
}
