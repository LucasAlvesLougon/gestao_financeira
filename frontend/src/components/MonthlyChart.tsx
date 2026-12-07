import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { monthLabel } from '../lib/dates'
import { formatBRL } from '../lib/money'
import type { MonthlySummary } from '../types'

const shortMonth = ({ year, month }: MonthlySummary) =>
  new Date(year, month - 1, 1)
    .toLocaleDateString('pt-BR', { month: 'short', year: '2-digit' })
    .replace('.', '')

// Rótulo do eixo em reais inteiros e compactos ("4,5 mil"), apenas para exibição.
// Sem "R$" para caber numa linha; o tooltip mostra o valor exato.
const axisLabel = (cents: number) =>
  Math.trunc(cents / 100).toLocaleString('pt-BR', { notation: 'compact' })

export default function MonthlyChart({ data }: { data: MonthlySummary[] }) {
  const rows = data.map((item) => ({ ...item, label: shortMonth(item) }))
  const empty = data.every((item) => item.income_cents === 0 && item.expense_cents === 0)

  if (empty) {
    return <p className="muted">Ainda não há lançamentos nos últimos meses.</p>
  }

  return (
    <>
      <div className="history-box" aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 8, right: 8, left: 8, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border)" />
            <XAxis dataKey="label" tick={{ fill: 'var(--muted)', fontSize: 12 }} />
            <YAxis
              width={56}
              tickFormatter={axisLabel}
              tick={{ fill: 'var(--muted)', fontSize: 12 }}
            />
            <Tooltip
              formatter={(value) => formatBRL(Number(value))}
              contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)' }}
            />
            <Legend />
            <Bar dataKey="income_cents" name="Receitas" fill="var(--positive)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="expense_cents" name="Despesas" fill="var(--negative)" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Mesmos dados do gráfico, em texto, para leitores de tela. O sr-only fica
          num div: uma tabela ignora largura de 1px e alargaria a página. */}
      <div className="sr-only">
      <table>
        <caption>Receitas e despesas por mês</caption>
        <thead>
          <tr>
            <th>Mês</th>
            <th>Receitas</th>
            <th>Despesas</th>
            <th>Saldo</th>
          </tr>
        </thead>
        <tbody>
          {data.map((item) => (
            <tr key={`${item.year}-${item.month}`}>
              <td>{monthLabel(item)}</td>
              <td>{formatBRL(item.income_cents)}</td>
              <td>{formatBRL(item.expense_cents)}</td>
              <td>{formatBRL(item.balance_cents)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </>
  )
}
