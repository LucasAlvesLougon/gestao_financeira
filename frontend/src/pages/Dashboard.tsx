import { useMutation, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import MonthPicker from '../components/MonthPicker'
import TransactionForm from '../components/TransactionForm'
import UpcomingCard from '../components/UpcomingCard'
import { currentMonth, monthRange } from '../lib/dates'
import { api } from '../lib/api'
import { formatBRL } from '../lib/money'
import { useAccounts, useCategories, useRefreshFinance } from '../lib/queries'
import type { TransactionInput } from '../types'

// Recharts é o maior pacote do app; só é baixado quando o resumo aparece.
const CategoryChart = lazy(() => import('../components/CategoryChart'))
const MonthlyChart = lazy(() => import('../components/MonthlyChart'))

const HISTORY_MONTHS = 6

function Stat({ label, cents, tone }: { label: string; cents?: number; tone?: string }) {
  return (
    <div className="card stat">
      <span className="muted">{label}</span>
      <strong className={`stat-value ${tone ?? ''}`}>{cents === undefined ? '—' : formatBRL(cents)}</strong>
    </div>
  )
}

function tone(cents?: number): string {
  if (cents === undefined || cents === 0) return ''
  return cents > 0 ? 'positive' : 'negative'
}

export default function Dashboard() {
  const [month, setMonth] = useState(currentMonth)
  const { start, end } = monthRange(month)
  const refresh = useRefreshFinance()

  const accounts = useAccounts()
  const categories = useCategories()
  const balance = useQuery({ queryKey: ['balance'], queryFn: api.balance })
  const summary = useQuery({
    queryKey: ['summary', month.year, month.month],
    queryFn: () => api.monthlySummary(month.year, month.month),
  })
  const byCategory = useQuery({
    queryKey: ['byCategory', start, end],
    queryFn: () => api.expensesByCategory(start, end),
  })

  const history = useQuery({
    queryKey: ['history', month.year, month.month, HISTORY_MONTHS],
    queryFn: () => api.monthlyHistory(month.year, month.month, HISTORY_MONTHS),
  })

  const upcoming = useQuery({
    queryKey: ['upcoming', month.year, month.month],
    queryFn: () => api.upcomingRecurring(month.year, month.month),
  })

  const create = useMutation({
    mutationFn: (input: TransactionInput) => api.createTransaction(input),
    onSuccess: refresh,
  })

  const failed = accounts.isError || categories.isError || balance.isError || summary.isError
  const loadingForm = accounts.isPending || categories.isPending

  return (
    <>
      <section className="card" aria-labelledby="quick-title">
        <h2 id="quick-title">Novo lançamento</h2>
        {loadingForm ? (
          <p className="muted">Carregando…</p>
        ) : accounts.data && categories.data ? (
          <TransactionForm
            accounts={accounts.data}
            categories={categories.data}
            submitLabel="Lançar"
            onSubmit={async (input) => {
              await create.mutateAsync(input)
            }}
          />
        ) : null}
      </section>

      <div className="section-head">
        <h2>Resumo</h2>
        <MonthPicker value={month} onChange={setMonth} />
      </div>

      {failed && (
        <p role="alert" className="error">
          Não foi possível carregar os dados. Verifique a conexão e recarregue a página.
        </p>
      )}

      <div className="stats">
        <Stat label="Saldo total" cents={balance.data?.total_balance_cents} tone={tone(balance.data?.total_balance_cents)} />
        <Stat label="Receitas do mês" cents={summary.data?.income_cents} tone="positive" />
        <Stat label="Despesas do mês" cents={summary.data?.expense_cents} tone="negative" />
        <Stat label="Saldo do mês" cents={summary.data?.balance_cents} tone={tone(summary.data?.balance_cents)} />
      </div>

      {upcoming.data && categories.data && (
        <UpcomingCard
          items={upcoming.data}
          categories={categories.data}
          month={month}
          monthBalanceCents={summary.data?.balance_cents}
        />
      )}

      <section className="card" aria-labelledby="history-title">
        <h2 id="history-title">Evolução dos últimos {HISTORY_MONTHS} meses (R$)</h2>
        {history.isPending ? (
          <p className="muted">Carregando…</p>
        ) : history.data ? (
          <Suspense fallback={<p className="muted">Carregando…</p>}>
            <MonthlyChart data={history.data} />
          </Suspense>
        ) : null}
      </section>

      <div className="columns">
        <section className="card" aria-labelledby="cat-title">
          <h2 id="cat-title">Despesas por categoria</h2>
          {byCategory.isPending ? (
            <p className="muted">Carregando…</p>
          ) : byCategory.data ? (
            <Suspense fallback={<p className="muted">Carregando…</p>}>
              <CategoryChart data={byCategory.data} />
            </Suspense>
          ) : null}
        </section>

        <section className="card" aria-labelledby="acc-title">
          <h2 id="acc-title">Contas</h2>
          {balance.data && balance.data.accounts.length === 0 && (
            <p className="muted">Nenhuma conta ainda.</p>
          )}
          <ul className="list">
            {balance.data?.accounts.map((account) => (
              <li key={account.account_id}>
                <span>{account.name}</span>
                <strong className={tone(account.balance_cents)}>{formatBRL(account.balance_cents)}</strong>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  )
}
