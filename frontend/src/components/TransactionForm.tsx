import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { todayISO } from '../lib/dates'
import { ApiError } from '../lib/api'
import type { Account, Category, Transaction, TransactionInput, TransactionType } from '../types'
import AmountInput from './AmountInput'

// Lembra a última escolha: quem lança várias despesas seguidas na mesma conta e
// categoria só precisa digitar o valor e apertar Enter.
const LAST_KEY = 'gf_last_choice'

interface LastChoice {
  type?: TransactionType
  account?: number
  category?: Partial<Record<TransactionType, number>>
}

function loadLast(): LastChoice {
  try {
    return JSON.parse(localStorage.getItem(LAST_KEY) ?? '{}') as LastChoice
  } catch {
    return {}
  }
}

function saveLast(choice: LastChoice): void {
  try {
    localStorage.setItem(LAST_KEY, JSON.stringify(choice))
  } catch {
    // sem armazenamento: apenas não lembra a última escolha
  }
}

function pickCategory(
  categories: Category[],
  type: TransactionType,
  remembered?: number,
): number | undefined {
  const ofType = categories.filter((category) => category.type === type)
  return ofType.find((category) => category.id === remembered)?.id ?? ofType[0]?.id
}

interface Props {
  accounts: Account[]
  categories: Category[]
  initial?: Transaction
  submitLabel: string
  onSubmit: (input: TransactionInput) => Promise<void>
  onCancel?: () => void
}

export default function TransactionForm({
  accounts,
  categories,
  initial,
  submitLabel,
  onSubmit,
  onCancel,
}: Props) {
  const [last] = useState(loadLast)
  const [type, setType] = useState<TransactionType>(initial?.type ?? last.type ?? 'expense')
  const [amount, setAmount] = useState(initial?.amount_cents ?? 0)
  const [accountId, setAccountId] = useState<number | undefined>(
    initial?.account_id ??
      accounts.find((account) => account.id === last.account)?.id ??
      accounts[0]?.id,
  )
  const [categoryId, setCategoryId] = useState<number | undefined>(
    initial?.category_id ?? pickCategory(categories, type, last.category?.[type]),
  )
  const [date, setDate] = useState(initial?.date ?? todayISO())
  const [description, setDescription] = useState(initial?.description ?? '')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const amountRef = useRef<HTMLInputElement>(null)
  const savedTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)

  useEffect(() => () => clearTimeout(savedTimer.current), [])

  if (accounts.length === 0) {
    return (
      <p className="muted">
        Para lançar, crie primeiro uma conta em <Link to="/settings">Cadastros</Link>.
      </p>
    )
  }

  const categoriesOfType = categories.filter((category) => category.type === type)

  function changeType(next: TransactionType) {
    setType(next)
    setCategoryId(pickCategory(categories, next, loadLast().category?.[next]))
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (amount <= 0) {
      setError('Informe um valor maior que zero.')
      amountRef.current?.focus()
      return
    }
    if (accountId === undefined || categoryId === undefined) {
      setError('Escolha a conta e a categoria.')
      return
    }

    setSaving(true)
    try {
      await onSubmit({
        amount_cents: amount,
        date,
        type,
        description: description.trim() || null,
        account_id: accountId,
        category_id: categoryId,
      })
      const previous = loadLast()
      saveLast({
        type,
        account: accountId,
        category: { ...previous.category, [type]: categoryId },
      })
      if (!initial) {
        // pronto para o próximo lançamento
        setAmount(0)
        setDescription('')
        setSaved(true)
        clearTimeout(savedTimer.current)
        savedTimer.current = setTimeout(() => setSaved(false), 2000)
        amountRef.current?.focus()
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Não foi possível salvar.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="tx-form" onSubmit={handleSubmit}>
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

      <label className="field-amount">
        Valor (R$)
        <AmountInput ref={amountRef} value={amount} onChange={setAmount} autoFocus={!initial} />
      </label>

      <label>
        Categoria
        <select
          value={categoryId ?? ''}
          onChange={(e) => setCategoryId(Number(e.target.value))}
          required
        >
          {categoriesOfType.map((category) => (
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
        Data
        <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
      </label>

      <label className="field-wide">
        Descrição <span className="muted">(opcional)</span>
        <input
          type="text"
          maxLength={255}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </label>

      <div className="form-actions">
        <button type="submit" className="primary" disabled={saving}>
          {saving ? 'Salvando…' : submitLabel}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel}>
            Cancelar
          </button>
        )}
        <span role="status" className="saved">
          {saved ? 'Lançado ✓' : ''}
        </span>
      </div>

      {error && (
        <p role="alert" className="error field-wide">
          {error}
        </p>
      )}
    </form>
  )
}
