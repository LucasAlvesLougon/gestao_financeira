import { monthLabel, shiftMonth } from '../lib/dates'
import type { YearMonth } from '../lib/dates'

export default function MonthPicker({
  value,
  onChange,
}: {
  value: YearMonth
  onChange: (next: YearMonth) => void
}) {
  return (
    <div className="month-picker" role="group" aria-label="Mês">
      <button type="button" onClick={() => onChange(shiftMonth(value, -1))} aria-label="Mês anterior">
        ‹
      </button>
      <strong aria-live="polite">{monthLabel(value)}</strong>
      <button type="button" onClick={() => onChange(shiftMonth(value, 1))} aria-label="Próximo mês">
        ›
      </button>
    </div>
  )
}
