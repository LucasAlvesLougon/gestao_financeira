import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { formatBRL } from '../lib/money'
import type { CategoryExpense } from '../types'

// Participação em % com uma casa decimal, calculada só para exibição.
function share(part: number, total: number): string {
  if (total === 0) return '0%'
  return `${(Math.round((part * 1000) / total) / 10).toLocaleString('pt-BR')}%`
}

export default function CategoryChart({ data }: { data: CategoryExpense[] }) {
  const total = data.reduce((sum, item) => sum + item.total_cents, 0)

  if (data.length === 0) {
    return <p className="muted">Sem despesas neste mês.</p>
  }

  return (
    <div className="chart-grid">
      <div className="chart-box" aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="total_cents"
              nameKey="name"
              innerRadius="55%"
              outerRadius="90%"
              paddingAngle={2}
              stroke="none"
            >
              {data.map((item) => (
                <Cell key={item.category_id} fill={item.color} />
              ))}
            </Pie>
            <Tooltip formatter={(value) => formatBRL(Number(value))} />
          </PieChart>
        </ResponsiveContainer>
      </div>

      {/* A lista é a versão acessível do gráfico: mesmos dados, em texto. */}
      <ul className="legend">
        {data.map((item) => (
          <li key={item.category_id}>
            <span className="dot" style={{ background: item.color }} />
            <span className="legend-name">{item.name}</span>
            <span className="legend-share">{share(item.total_cents, total)}</span>
            <strong>{formatBRL(item.total_cents)}</strong>
          </li>
        ))}
      </ul>
    </div>
  )
}
