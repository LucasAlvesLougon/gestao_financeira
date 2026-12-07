import { describe, expect, it } from 'vitest'
import {
  currentMonth,
  formatDateBR,
  monthLabel,
  monthRange,
  shiftMonth,
  todayISO,
} from './dates'

describe('datas', () => {
  it('todayISO usa o dia local, sem passar por UTC', () => {
    // 23h30 no fuso local: toISOString() poderia já devolver o dia seguinte
    expect(todayISO(new Date(2026, 11, 31, 23, 30))).toBe('2026-12-31')
    expect(todayISO(new Date(2026, 0, 5, 0, 10))).toBe('2026-01-05')
  })

  it('monthRange cobre meses curtos e anos bissextos', () => {
    expect(monthRange({ year: 2026, month: 12 })).toEqual({ start: '2026-12-01', end: '2026-12-31' })
    expect(monthRange({ year: 2026, month: 2 })).toEqual({ start: '2026-02-01', end: '2026-02-28' })
    expect(monthRange({ year: 2028, month: 2 })).toEqual({ start: '2028-02-01', end: '2028-02-29' })
    expect(monthRange({ year: 2026, month: 11 }).end).toBe('2026-11-30')
  })

  it('shiftMonth atravessa a virada de ano nos dois sentidos', () => {
    expect(shiftMonth({ year: 2026, month: 12 }, 1)).toEqual({ year: 2027, month: 1 })
    expect(shiftMonth({ year: 2026, month: 1 }, -1)).toEqual({ year: 2025, month: 12 })
    expect(shiftMonth({ year: 2026, month: 6 }, 0)).toEqual({ year: 2026, month: 6 })
    expect(shiftMonth({ year: 2026, month: 1 }, -13)).toEqual({ year: 2024, month: 12 })
  })

  it('formatDateBR inverte a data sem usar Date', () => {
    expect(formatDateBR('2026-12-03')).toBe('03/12/2026')
  })

  it('currentMonth e monthLabel', () => {
    expect(currentMonth(new Date(2026, 11, 7))).toEqual({ year: 2026, month: 12 })
    expect(monthLabel({ year: 2026, month: 12 })).toBe('dezembro de 2026')
  })
})
