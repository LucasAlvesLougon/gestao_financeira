import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import AmountInput from '../components/AmountInput'
import { api, ApiError } from '../lib/api'
import { formatDateBR, todayISO } from '../lib/dates'
import { formatBRL } from '../lib/money'
import { useAccounts, useCategories, useRefreshFinance } from '../lib/queries'
import type { Debt, DebtInput, DebtPaymentInput } from '../types'

const STATUS_LABEL: Record<Debt['status'], string> = {
  active: 'Em andamento',
  overdue: 'Prazo vencido',
  paid: 'Quitada',
}

function errorText(err: unknown): string {
  return err instanceof ApiError ? err.message : 'Não foi possível concluir a operação.'
}

/** 3456 pontos-base -> "34%" (arredonda para baixo, só para exibição). */
function percent(bp: number): string {
  return `${Math.floor(bp / 100)}%`
}

/** "2027-03-31" -> "mar/2027" */
function monthYear(iso: string): string {
  const [year, month] = iso.split('-').map(Number)
  return new Date(year, month - 1, 1)
    .toLocaleDateString('pt-BR', { month: 'short', year: 'numeric' })
    .replace('.', '')
    .replace(' de ', '/')
}

function DebtForm({
  initial,
  submitLabel,
  onSubmit,
  onCancel,
}: {
  initial?: Debt
  submitLabel: string
  onSubmit: (input: DebtInput) => Promise<void>
  onCancel?: () => void
}) {
  const [name, setName] = useState(initial?.name ?? '')
  const [creditor, setCreditor] = useState(initial?.creditor ?? '')
  const [total, setTotal] = useState(initial?.total_cents ?? 0)
  const [paidBefore, setPaidBefore] = useState(initial?.paid_before_cents ?? 0)
  const [startDate, setStartDate] = useState(initial?.start_date ?? todayISO())
  const [targetDate, setTargetDate] = useState(initial?.target_date ?? '')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (!name.trim()) return setError('Dê um nome para a dívida.')
    if (total <= 0) return setError('Informe o valor total da dívida.')
    if (paidBefore > total) return setError('O valor já pago não pode passar do total.')
    if (targetDate && targetDate < startDate) return setError('O prazo não pode ser antes do início.')
    setSaving(true)
    try {
      await onSubmit({
        name: name.trim(),
        creditor: creditor.trim() || null,
        total_cents: total,
        paid_before_cents: paidBefore,
        start_date: startDate,
        target_date: targetDate || null,
      })
      if (!initial) {
        setName('')
        setCreditor('')
        setTotal(0)
        setPaidBefore(0)
        setTargetDate('')
      }
    } catch (err) {
      setError(errorText(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="tx-form" onSubmit={handleSubmit}>
      <label>
        Nome
        <input
          value={name}
          maxLength={120}
          required
          placeholder="Ex.: Empréstimo, Financiamento"
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      <label>
        Credor <span className="muted">(opcional)</span>
        <input value={creditor} maxLength={120} onChange={(e) => setCreditor(e.target.value)} />
      </label>
      <label className="field-amount">
        Valor total (R$)
        <AmountInput value={total} onChange={setTotal} />
      </label>
      <label className="field-amount">
        Já pago antes (R$)
        <AmountInput value={paidBefore} onChange={setPaidBefore} />
      </label>
      <label>
        Início
        <input type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} />
      </label>
      <label>
        Quitar até <span className="muted">(opcional)</span>
        <input type="date" value={targetDate} min={startDate} onChange={(e) => setTargetDate(e.target.value)} />
      </label>
      <p className="muted field-wide hint">
        “Já pago antes” é o que você pagou antes de cadastrar a dívida aqui. Daqui em diante,
        registre cada pagamento pelo botão da dívida: ele vira uma despesa no extrato.
      </p>
      <div className="form-actions">
        <button type="submit" className="primary" disabled={saving}>
          {saving ? 'Salvando…' : submitLabel}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel}>
            Cancelar
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="error field-wide">
          {error}
        </p>
      )}
    </form>
  )
}

function PaymentForm({ debt, onDone }: { debt: Debt; onDone: () => void }) {
  const accounts = useAccounts()
  const categories = useCategories()
  const refreshFinance = useRefreshFinance()
  const [amount, setAmount] = useState(
    Math.min(debt.suggested_monthly_cents ?? 0, debt.remaining_cents),
  )
  const [date, setDate] = useState(todayISO)
  const [accountId, setAccountId] = useState<number | undefined>()
  const [categoryId, setCategoryId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  const pay = useMutation({
    mutationFn: (input: DebtPaymentInput) => api.payDebt(debt.id, input),
    onSuccess: async () => {
      await refreshFinance()
      onDone()
    },
    onError: (err) => setError(errorText(err)),
  })

  const selectedAccount = accountId ?? accounts.data?.[0]?.id
  const expenseCategories = categories.data?.filter((category) => category.type === 'expense') ?? []

  if (accounts.data?.length === 0) {
    return (
      <p className="muted">
        Para registrar um pagamento, crie uma conta em <Link to="/settings">Cadastros</Link>.
      </p>
    )
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (amount <= 0) return setError('Informe o valor pago.')
    if (selectedAccount === undefined) return setError('Escolha a conta de onde saiu o dinheiro.')
    pay.mutate({
      amount_cents: amount,
      date,
      account_id: selectedAccount,
      category_id: categoryId,
      description: null,
    })
  }

  return (
    <form className="tx-form payment-form" onSubmit={handleSubmit}>
      <label className="field-amount">
        Valor pago (R$)
        <AmountInput value={amount} onChange={setAmount} autoFocus />
      </label>
      <label>
        Data
        <input type="date" required value={date} onChange={(e) => setDate(e.target.value)} />
      </label>
      <label>
        Conta
        <select value={selectedAccount ?? ''} onChange={(e) => setAccountId(Number(e.target.value))}>
          {accounts.data?.map((account) => (
            <option key={account.id} value={account.id}>
              {account.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Categoria
        <select
          value={categoryId ?? ''}
          onChange={(e) => setCategoryId(e.target.value ? Number(e.target.value) : null)}
        >
          <option value="">Dívidas (automática)</option>
          {expenseCategories
            .filter((category) => category.name !== 'Dívidas')
            .map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
        </select>
      </label>
      {amount > debt.remaining_cents && debt.remaining_cents > 0 && (
        <p className="muted field-wide hint">
          O valor passa do que falta ({formatBRL(debt.remaining_cents)}). Se houve juros, edite o total
          da dívida.
        </p>
      )}
      <div className="form-actions">
        <button type="submit" className="primary" disabled={pay.isPending}>
          {pay.isPending ? 'Salvando…' : 'Registrar pagamento'}
        </button>
        <button type="button" onClick={onDone}>
          Cancelar
        </button>
      </div>
      {error && (
        <p role="alert" className="error field-wide">
          {error}
        </p>
      )}
    </form>
  )
}

function Payments({ debt }: { debt: Debt }) {
  const refreshFinance = useRefreshFinance()
  const payments = useQuery({
    queryKey: ['debtPayments', debt.id],
    queryFn: () => api.debtPayments(debt.id),
  })
  const remove = useMutation({
    mutationFn: (id: number) => api.deleteTransaction(id),
    onSettled: refreshFinance,
  })

  if (payments.isPending) return <p className="muted">Carregando…</p>
  if (!payments.data?.length) {
    return (
      <p className="muted">
        Nenhum pagamento registrado no app
        {debt.paid_before_cents > 0 && ` (já pago antes: ${formatBRL(debt.paid_before_cents)})`}.
      </p>
    )
  }
  return (
    <ul className="list">
      {payments.data.map((payment) => (
        <li key={payment.id}>
          <span>
            {formatDateBR(payment.date)} <span className="muted">· {payment.description}</span>
          </span>
          <span className="actions">
            <strong>{formatBRL(payment.amount_cents)}</strong>
            <button
              type="button"
              className="link-button danger"
              onClick={() => {
                if (window.confirm('Excluir este pagamento? Ele também sai do extrato.')) {
                  remove.mutate(payment.id)
                }
              }}
            >
              Excluir
            </button>
          </span>
        </li>
      ))}
    </ul>
  )
}

function DebtCard({ debt }: { debt: Debt }) {
  const queryClient = useQueryClient()
  const refreshFinance = useRefreshFinance()
  const [mode, setMode] = useState<'none' | 'pay' | 'payments' | 'edit'>('none')
  const [error, setError] = useState<string | null>(null)

  const update = useMutation({
    mutationFn: (input: DebtInput) => api.updateDebt(debt.id, input),
    onSuccess: () => setMode('none'),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['debts'] }),
  })
  const remove = useMutation({
    mutationFn: () => api.deleteDebt(debt.id),
    onError: (err) => setError(errorText(err)),
    onSettled: refreshFinance,
  })

  const toggle = (next: typeof mode) => setMode((current) => (current === next ? 'none' : next))

  return (
    <article className={`card debt debt-${debt.status}`} aria-labelledby={`debt-${debt.id}`}>
      <div className="debt-head">
        <div>
          <h3 id={`debt-${debt.id}`}>{debt.name}</h3>
          {debt.creditor && <span className="muted">{debt.creditor}</span>}
        </div>
        <span className={`status status-${debt.status}`}>{STATUS_LABEL[debt.status]}</span>
      </div>

      <div
        className="progress"
        role="progressbar"
        aria-label={`Progresso de ${debt.name}`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.floor(debt.progress_bp / 100)}
      >
        <div className="progress-bar" style={{ width: `${debt.progress_bp / 100}%` }} />
      </div>

      <dl className="debt-numbers">
        <div>
          <dt>Pago</dt>
          <dd>
            {formatBRL(debt.paid_cents)} <span className="muted">({percent(debt.progress_bp)})</span>
          </dd>
        </div>
        <div>
          <dt>Falta</dt>
          <dd className={debt.remaining_cents > 0 ? 'negative' : 'positive'}>{formatBRL(debt.remaining_cents)}</dd>
        </div>
        <div>
          <dt>Total</dt>
          <dd>{formatBRL(debt.total_cents)}</dd>
        </div>
        {debt.target_date && (
          <div>
            <dt>Prazo</dt>
            <dd>
              {monthYear(debt.target_date)}
              {debt.status !== 'paid' && debt.months_left !== null && debt.months_left > 0 && (
                <span className="muted"> · {debt.months_left} {debt.months_left === 1 ? 'mês' : 'meses'}</span>
              )}
            </dd>
          </div>
        )}
        {debt.suggested_monthly_cents !== null && (
          <div>
            <dt>Para quitar no prazo</dt>
            <dd>
              <strong>{formatBRL(debt.suggested_monthly_cents)}</strong>/mês
            </dd>
          </div>
        )}
      </dl>

      {debt.status === 'overdue' && (
        <p className="error">O prazo passou e ainda faltam {formatBRL(debt.remaining_cents)}. Ajuste o prazo em “Editar”.</p>
      )}
      {debt.last_payment_date && (
        <p className="muted hint">
          Último pagamento em {formatDateBR(debt.last_payment_date)} · {debt.payments_count} no app
        </p>
      )}

      <div className="actions debt-actions">
        {debt.status !== 'paid' && (
          <button type="button" className="primary" onClick={() => toggle('pay')}>
            Registrar pagamento
          </button>
        )}
        <button type="button" onClick={() => toggle('payments')} aria-expanded={mode === 'payments'}>
          Pagamentos
        </button>
        <button type="button" onClick={() => toggle('edit')}>
          Editar
        </button>
        <button
          type="button"
          className="link-button danger"
          onClick={() => {
            if (window.confirm(`Excluir a dívida "${debt.name}"? Os pagamentos já feitos continuam no extrato.`)) {
              remove.mutate()
            }
          }}
        >
          Excluir
        </button>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}

      {mode === 'pay' && <PaymentForm debt={debt} onDone={() => setMode('none')} />}
      {mode === 'payments' && <Payments debt={debt} />}
      {mode === 'edit' && (
        <DebtForm
          initial={debt}
          submitLabel="Salvar"
          onSubmit={async (input) => {
            await update.mutateAsync(input)
          }}
          onCancel={() => setMode('none')}
        />
      )}
    </article>
  )
}

export default function Debts() {
  const queryClient = useQueryClient()
  const debts = useQuery({ queryKey: ['debts'], queryFn: api.debts })
  const [showForm, setShowForm] = useState(false)

  const create = useMutation({
    mutationFn: (input: DebtInput) => api.createDebt(input),
    onSuccess: () => setShowForm(false),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['debts'] }),
  })

  const list = debts.data ?? []
  const open = list.filter((debt) => debt.status !== 'paid')
  const totalRemaining = open.reduce((sum, debt) => sum + debt.remaining_cents, 0)
  const totalPaid = list.reduce((sum, debt) => sum + debt.paid_cents, 0)
  const monthlyNeeded = open.reduce((sum, debt) => sum + (debt.suggested_monthly_cents ?? 0), 0)

  return (
    <>
      <div className="stats">
        <div className="card stat">
          <span className="muted">Falta pagar</span>
          <strong className={`stat-value ${totalRemaining > 0 ? 'negative' : ''}`}>{formatBRL(totalRemaining)}</strong>
        </div>
        <div className="card stat">
          <span className="muted">Já pago</span>
          <strong className="stat-value positive">{formatBRL(totalPaid)}</strong>
        </div>
        <div className="card stat">
          <span className="muted">Por mês para cumprir os prazos</span>
          <strong className="stat-value">{formatBRL(monthlyNeeded)}</strong>
        </div>
        <div className="card stat">
          <span className="muted">Dívidas em aberto</span>
          <strong className="stat-value">{open.length}</strong>
        </div>
      </div>

      <section className="card" aria-labelledby="debts-title">
        <div className="section-head">
          <h2 id="debts-title">Dívidas</h2>
          <button type="button" className="primary" onClick={() => setShowForm((v) => !v)} aria-expanded={showForm}>
            {showForm ? 'Fechar' : 'Nova dívida'}
          </button>
        </div>
        {showForm && (
          <DebtForm
            submitLabel="Adicionar dívida"
            onSubmit={async (input) => {
              await create.mutateAsync(input)
            }}
          />
        )}
        {debts.isError && (
          <p role="alert" className="error">
            Não foi possível carregar as dívidas.
          </p>
        )}
        {debts.isPending && <p className="muted">Carregando…</p>}
        {debts.data?.length === 0 && !showForm && (
          <p className="muted">
            Nenhuma dívida cadastrada. Cadastre empréstimos, financiamentos ou parcelamentos para
            acompanhar quanto já pagou e quanto falta.
          </p>
        )}
      </section>

      {list.map((debt) => (
        <DebtCard key={debt.id} debt={debt} />
      ))}
    </>
  )
}
