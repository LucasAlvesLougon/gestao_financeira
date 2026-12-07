import { formatDateBR, monthLabel } from '../lib/dates'
import type { YearMonth } from '../lib/dates'
import { formatBRL } from '../lib/money'
import type { Category, UpcomingItem } from '../types'

/**
 * Recorrentes que ainda vão cair no mês. Não entram no saldo nem nos totais do
 * mês: viram lançamento só na data do vencimento.
 */
export default function UpcomingCard({
  items,
  categories,
  month,
  monthBalanceCents,
}: {
  items: UpcomingItem[]
  categories: Category[]
  month: YearMonth
  monthBalanceCents: number | undefined
}) {
  if (items.length === 0) return null

  const categoryById = new Map(categories.map((category) => [category.id, category]))
  const signed = (item: UpcomingItem) => (item.type === 'income' ? item.amount_cents : -item.amount_cents)
  const upcomingNet = items.reduce((sum, item) => sum + signed(item), 0)
  const forecast = monthBalanceCents === undefined ? undefined : monthBalanceCents + upcomingNet

  return (
    <section className="card upcoming" aria-labelledby="upcoming-title">
      <div className="section-head">
        <h2 id="upcoming-title">A vencer em {monthLabel(month)}</h2>
        <span className="muted hint">Ainda não entram no saldo</span>
      </div>
      <ul className="list">
        {items.map((item) => {
          const category = categoryById.get(item.category_id)
          const value = signed(item)
          return (
            <li key={`${item.rule_id}-${item.date}`}>
              <span>
                <span className="dot" style={{ background: category?.color ?? '#808080' }} />
                {item.description ?? category?.name ?? 'Recorrente'}{' '}
                <span className="muted">· {formatDateBR(item.date)}</span>
              </span>
              <strong className={value > 0 ? 'positive' : 'negative'}>{formatBRL(value)}</strong>
            </li>
          )
        })}
      </ul>
      {forecast !== undefined && (
        <p className="upcoming-forecast">
          Saldo previsto do mês, com o que ainda vai cair:{' '}
          <strong className={forecast >= 0 ? 'positive' : 'negative'}>{formatBRL(forecast)}</strong>
        </p>
      )}
    </section>
  )
}
