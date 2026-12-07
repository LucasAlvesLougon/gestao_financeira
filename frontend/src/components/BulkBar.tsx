import { useState } from 'react'
import { formatBRL } from '../lib/money'
import type { Account, Category, Transaction } from '../types'

interface Props {
  selected: Transaction[]
  accounts: Account[]
  categories: Category[]
  busy: boolean
  onApply: (changes: { category_id?: number; account_id?: number }) => void
  onDelete: () => void
  onClear: () => void
}

/** Ações sobre os lançamentos marcados: trocar categoria, mover de conta, excluir. */
export default function BulkBar({ selected, accounts, categories, busy, onApply, onDelete, onClear }: Props) {
  const [categoryId, setCategoryId] = useState('')
  const [accountId, setAccountId] = useState('')

  const types = new Set(selected.map((transaction) => transaction.type))
  // Só dá para trocar a categoria quando todos são do mesmo tipo (despesa ou receita).
  const commonType = types.size === 1 ? [...types][0] : null
  const total = selected.reduce(
    (sum, t) => sum + (t.type === 'income' ? t.amount_cents : -t.amount_cents),
    0,
  )
  const canApply = (categoryId !== '' && commonType !== null) || accountId !== ''

  function apply() {
    const changes: { category_id?: number; account_id?: number } = {}
    if (categoryId !== '' && commonType !== null) changes.category_id = Number(categoryId)
    if (accountId !== '') changes.account_id = Number(accountId)
    onApply(changes)
    setCategoryId('')
    setAccountId('')
  }

  return (
    <div className="bulk-bar" role="region" aria-label="Ações nos lançamentos selecionados">
      <span className="bulk-count" aria-live="polite">
        <strong>{selected.length}</strong> selecionado(s) ·{' '}
        <span className={total >= 0 ? 'positive' : 'negative'}>{formatBRL(total)}</span>
      </span>

      <label className="bulk-field">
        <span className="sr-only">Nova categoria</span>
        <select
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value)}
          disabled={commonType === null || busy}
          title={commonType === null ? 'Selecione só despesas ou só receitas para trocar a categoria' : undefined}
        >
          <option value="">{commonType === null ? 'Categoria (tipos misturados)' : 'Trocar categoria…'}</option>
          {categories
            .filter((category) => category.type === commonType)
            .map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
        </select>
      </label>

      <label className="bulk-field">
        <span className="sr-only">Nova conta</span>
        <select value={accountId} onChange={(e) => setAccountId(e.target.value)} disabled={busy}>
          <option value="">Mover para conta…</option>
          {accounts.map((account) => (
            <option key={account.id} value={account.id}>
              {account.name}
            </option>
          ))}
        </select>
      </label>

      <button type="button" className="btn-small" onClick={apply} disabled={!canApply || busy}>
        Aplicar
      </button>
      <button type="button" className="btn-small btn-danger" onClick={onDelete} disabled={busy}>
        Excluir selecionados
      </button>
      <button type="button" className="link-button" onClick={onClear} disabled={busy}>
        Limpar seleção
      </button>
    </div>
  )
}
