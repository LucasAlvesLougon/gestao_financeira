import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import AmountInput from '../components/AmountInput'
import MonthPicker from '../components/MonthPicker'
import { api, ApiError } from '../lib/api'
import { currentMonth, formatDateBR, monthLabel, todayISO } from '../lib/dates'
import { formatBRL } from '../lib/money'
import { useAccounts, useCategories, useRefreshFinance } from '../lib/queries'
import type { Account, Category, RecurringRule, RecurringRuleInput, TransactionType } from '../types'

function errorText(err: unknown): string {
  return err instanceof ApiError ? err.message : 'Não foi possível concluir a operação.'
}

function toInput(rule: RecurringRule): RecurringRuleInput {
  const { id: _id, ...input } = rule
  return input
}

/** Formulário de recorrente. Com `initial`, edita (o tipo fica fixo). */
function RuleForm({
  accounts,
  categories,
  initial,
  submitLabel,
  onSubmit,
  onCancel,
}: {
  accounts: Account[]
  categories: Category[]
  initial?: RecurringRule
  submitLabel: string
  onSubmit: (input: RecurringRuleInput, applyToExisting: boolean) => Promise<void>
  onCancel?: () => void
}) {
  const isEdit = initial !== undefined
  const [type, setType] = useState<TransactionType>(initial?.type ?? 'expense')
  const [amount, setAmount] = useState(initial?.amount_cents ?? 0)
  const [description, setDescription] = useState(initial?.description ?? '')
  const [day, setDay] = useState(() => initial?.day_of_month ?? new Date().getDate())
  const ofType = categories.filter((category) => category.type === type)
  const [categoryId, setCategoryId] = useState<number | undefined>(initial?.category_id ?? ofType[0]?.id)
  const [accountId, setAccountId] = useState<number | undefined>(initial?.account_id ?? accounts[0]?.id)
  const [startDate, setStartDate] = useState(initial?.start_date ?? todayISO())
  const [endDate, setEndDate] = useState(initial?.end_date ?? '')
  // Na edição, por padrão a nova classificação vale também para o que já foi lançado.
  const [applyToExisting, setApplyToExisting] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  function changeType(next: TransactionType) {
    setType(next)
    setCategoryId(categories.find((category) => category.type === next)?.id)
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (amount <= 0) return setError('Informe um valor maior que zero.')
    if (categoryId === undefined || accountId === undefined) {
      return setError('Escolha a conta e a categoria.')
    }
    if (endDate && endDate < startDate) {
      return setError('O fim não pode ser antes do início.')
    }
    setSaving(true)
    try {
      await onSubmit(
        {
          amount_cents: amount,
          type,
          description: description.trim() || null,
          day_of_month: day,
          start_date: startDate,
          end_date: endDate || null,
          active: initial?.active ?? true,
          account_id: accountId,
          category_id: categoryId,
        },
        isEdit && applyToExisting,
      )
      if (!isEdit) {
        setAmount(0)
        setDescription('')
        setEndDate('')
      }
    } catch (err) {
      setError(errorText(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="tx-form" onSubmit={handleSubmit}>
      {isEdit ? (
        <p className="muted field-wide hint">
          Tipo: <strong>{type === 'expense' ? 'Despesa' : 'Receita'}</strong> (não muda na edição)
        </p>
      ) : (
        <div className="segmented" role="radiogroup" aria-label="Tipo">
          <button
            type="button"
            role="radio"
            aria-checked={type === 'expense'}
            className={type === 'expense' ? 'active expense' : ''}
            onClick={() => changeType('expense')}
          >
            Despesa
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={type === 'income'}
            className={type === 'income' ? 'active income' : ''}
            onClick={() => changeType('income')}
          >
            Receita
          </button>
        </div>
      )}

      <label className="field-wide">
        Descrição
        <input
          type="text"
          maxLength={255}
          placeholder="Ex.: Aluguel, Internet, Academia"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </label>

      <label className="field-amount">
        Valor (R$)
        <AmountInput value={amount} onChange={setAmount} />
      </label>

      <label>
        Todo dia
        <input
          type="number"
          min={1}
          max={31}
          required
          value={day}
          onChange={(e) => setDay(Math.min(31, Math.max(1, Number(e.target.value) || 1)))}
        />
      </label>

      <label>
        Categoria
        <select value={categoryId ?? ''} onChange={(e) => setCategoryId(Number(e.target.value))} required>
          {ofType.map((category) => (
            <option key={category.id} value={category.id}>
              {category.name}
            </option>
          ))}
        </select>
      </label>

      <label>
        Conta
        <select value={accountId ?? ''} onChange={(e) => setAccountId(Number(e.target.value))} required>
          {accounts.map((account) => (
            <option key={account.id} value={account.id}>
              {account.name}
            </option>
          ))}
        </select>
      </label>

      <label>
        Início
        <input type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} />
      </label>

      <label>
        Fim <span className="muted">(opcional)</span>
        <input type="date" value={endDate} min={startDate} onChange={(e) => setEndDate(e.target.value)} />
      </label>

      <p className="muted field-wide hint">Dia 31 em meses mais curtos cai no último dia do mês.</p>

      {isEdit && (
        <label className="field-wide checkbox-field">
          <input
            type="checkbox"
            checked={applyToExisting}
            onChange={(e) => setApplyToExisting(e.target.checked)}
          />
          <span>
            Atualizar também os lançamentos já gerados por esta recorrente
            <small className="muted"> (descrição, categoria e conta; valores e datas não mudam)</small>
          </span>
        </label>
      )}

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

function EditRuleDialog({
  rule,
  accounts,
  categories,
  onSubmit,
  onClose,
}: {
  rule: RecurringRule
  accounts: Account[]
  categories: Category[]
  onSubmit: (input: RecurringRuleInput, applyToExisting: boolean) => Promise<void>
  onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  return (
    <dialog ref={ref} className="dialog" onClose={onClose} aria-labelledby="edit-rule-title">
      <h2 id="edit-rule-title">Editar recorrente</h2>
      <RuleForm
        accounts={accounts}
        categories={categories}
        initial={rule}
        submitLabel="Salvar"
        onSubmit={async (input, applyToExisting) => {
          await onSubmit(input, applyToExisting)
          ref.current?.close()
        }}
        onCancel={() => ref.current?.close()}
      />
    </dialog>
  )
}

export default function Recurring() {
  const queryClient = useQueryClient()
  const refreshFinance = useRefreshFinance()
  const accounts = useAccounts()
  const categories = useCategories()
  const rules = useQuery({ queryKey: ['recurring'], queryFn: api.recurringRules })
  const [month, setMonth] = useState(currentMonth)
  const [editing, setEditing] = useState<RecurringRule | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const categoryById = useMemo(
    () => new Map(categories.data?.map((category) => [category.id, category])),
    [categories.data],
  )
  const accountName = useMemo(
    () => new Map(accounts.data?.map((account) => [account.id, account.name])),
    [accounts.data],
  )

  async function refreshAll() {
    await queryClient.invalidateQueries({ queryKey: ['recurring'] })
    await refreshFinance()
  }

  const create = useMutation({
    mutationFn: async (input: RecurringRuleInput) => {
      await api.createRecurringRule(input)
      // Gera já o lançamento deste mês, para a regra aparecer no resumo na hora.
      const now = currentMonth()
      return api.generateRecurring(now.year, now.month)
    },
    onSuccess: (result) => {
      setMessage(null)
      setNotice(
        result.created > 0
          ? 'Recorrente criada e lançada neste mês.'
          : 'Recorrente criada. Ela entra no extrato na data de cada vencimento.',
      )
    },
    onSettled: refreshAll,
  })

  const edit = useMutation({
    mutationFn: ({ id, input, applyToExisting }: { id: number; input: RecurringRuleInput; applyToExisting: boolean }) =>
      api.updateRecurringRule(id, input, applyToExisting),
    onSuccess: (_rule, { applyToExisting }) => {
      setMessage(null)
      setNotice(
        applyToExisting
          ? 'Recorrente atualizada, junto com os lançamentos já gerados.'
          : 'Recorrente atualizada. Vale a partir dos próximos lançamentos.',
      )
    },
    onSettled: refreshAll,
  })

  const toggle = useMutation({
    mutationFn: (rule: RecurringRule) =>
      api.updateRecurringRule(rule.id, { ...toInput(rule), active: !rule.active }),
    onError: (err) => setMessage(errorText(err)),
    onSettled: refreshAll,
  })

  const remove = useMutation({
    mutationFn: (id: number) => api.deleteRecurringRule(id),
    onError: (err) => setMessage(errorText(err)),
    onSettled: refreshAll,
  })

  const generate = useMutation({
    mutationFn: () => api.generateRecurring(month.year, month.month),
    onSuccess: (result) => {
      setMessage(null)
      setNotice(
        result.created === 0
          ? `Nada novo para lançar em ${monthLabel(month)}.`
          : `${result.created} lançamento(s) criado(s) em ${monthLabel(month)}.`,
      )
    },
    onError: (err) => setMessage(errorText(err)),
    onSettled: refreshFinance,
  })

  const ready = accounts.data && categories.data

  return (
    <>
      <section className="card" aria-labelledby="new-rule-title">
        <h2 id="new-rule-title">Nova recorrente</h2>
        <p className="muted">
          Para gastos e receitas que se repetem todo mês: aluguel, assinaturas, salário…
        </p>
        {!ready ? (
          <p className="muted">Carregando…</p>
        ) : accounts.data.length === 0 ? (
          <p className="muted">
            Crie primeiro uma conta em <Link to="/settings">Cadastros</Link>.
          </p>
        ) : (
          <RuleForm
            accounts={accounts.data}
            categories={categories.data}
            submitLabel="Adicionar recorrente"
            onSubmit={async (input) => {
              await create.mutateAsync(input)
            }}
          />
        )}
      </section>

      <section className="card" aria-labelledby="rules-title">
        <div className="section-head">
          <h2 id="rules-title">Recorrentes</h2>
          <div className="actions">
            <MonthPicker value={month} onChange={setMonth} />
            <button type="button" onClick={() => generate.mutate()} disabled={generate.isPending}>
              Lançar mês
            </button>
          </div>
        </div>
        <p className="muted">
          Cada recorrente entra no extrato quando a data dela chega (ao abrir o app); até lá ela
          aparece em “A vencer”, no Resumo. Use “Lançar mês” para meses anteriores; nada é duplicado.
        </p>

        {notice && (
          <p role="status" className="saved">
            {notice}
          </p>
        )}
        {message && (
          <p role="alert" className="error">
            {message}
          </p>
        )}
        {rules.isPending && <p className="muted">Carregando…</p>}
        {rules.data?.length === 0 && <p className="muted">Nenhuma recorrente cadastrada.</p>}

        <ul className="list rule-list">
          {rules.data?.map((rule) => {
            const category = categoryById.get(rule.category_id)
            const signed = rule.type === 'income' ? rule.amount_cents : -rule.amount_cents
            const name = rule.description ?? category?.name ?? 'Sem descrição'
            return (
              <li key={rule.id} className={rule.active ? '' : 'paused'}>
                <div className="rule-info">
                  <div className="rule-title">
                    <span className="dot" style={{ background: category?.color ?? '#808080' }} />
                    <strong>{name}</strong>
                    {!rule.active && <span className="badge">pausada</span>}
                    <strong className={`rule-amount ${signed > 0 ? 'positive' : 'negative'}`}>
                      {formatBRL(signed)}
                    </strong>
                  </div>
                  <span className="muted rule-details">
                    Todo dia {rule.day_of_month} · {category?.name ?? '—'} ·{' '}
                    {accountName.get(rule.account_id) ?? '—'} · desde {formatDateBR(rule.start_date)}
                    {rule.end_date ? ` até ${formatDateBR(rule.end_date)}` : ''}
                  </span>
                </div>
                <div className="row-actions">
                  <button
                    type="button"
                    className="btn-small"
                    aria-label={`Editar ${name}`}
                    onClick={() => setEditing(rule)}
                    disabled={!ready}
                  >
                    Editar
                  </button>
                  <button
                    type="button"
                    className="btn-small"
                    aria-label={`${rule.active ? 'Pausar' : 'Retomar'} ${name}`}
                    onClick={() => toggle.mutate(rule)}
                  >
                    {rule.active ? 'Pausar' : 'Retomar'}
                  </button>
                  <button
                    type="button"
                    className="btn-small btn-danger"
                    aria-label={`Excluir ${name}`}
                    onClick={() => {
                      if (
                        window.confirm(
                          'Excluir esta recorrente? Os lançamentos já feitos continuam no extrato.',
                        )
                      ) {
                        remove.mutate(rule.id)
                      }
                    }}
                  >
                    Excluir
                  </button>
                </div>
              </li>
            )
          })}
        </ul>
      </section>

      {editing && accounts.data && categories.data && (
        <EditRuleDialog
          rule={editing}
          accounts={accounts.data}
          categories={categories.data}
          onSubmit={async (input, applyToExisting) => {
            await edit.mutateAsync({ id: editing.id, input, applyToExisting })
          }}
          onClose={() => setEditing(null)}
        />
      )}
    </>
  )
}
