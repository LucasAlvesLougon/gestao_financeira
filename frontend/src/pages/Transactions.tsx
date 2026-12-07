import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import BulkBar from '../components/BulkBar'
import MonthPicker from '../components/MonthPicker'
import TransactionForm from '../components/TransactionForm'
import { api, ApiError } from '../lib/api'
import { currentMonth, formatDateBR, monthRange } from '../lib/dates'
import type { YearMonth } from '../lib/dates'
import { formatBRL } from '../lib/money'
import { useAccounts, useCategories, useRefreshFinance } from '../lib/queries'
import type { Account, Category, Transaction, TransactionInput } from '../types'

function EditDialog({
  transaction,
  accounts,
  categories,
  onSubmit,
  onClose,
}: {
  transaction: Transaction
  accounts: Account[]
  categories: Category[]
  onSubmit: (input: TransactionInput) => Promise<void>
  onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  return (
    <dialog ref={ref} className="dialog" onClose={onClose} aria-labelledby="edit-title">
      <h2 id="edit-title">Editar lançamento</h2>
      <TransactionForm
        accounts={accounts}
        categories={categories}
        initial={transaction}
        submitLabel="Salvar"
        onSubmit={async (input) => {
          await onSubmit(input)
          ref.current?.close()
        }}
        onCancel={() => ref.current?.close()}
      />
    </dialog>
  )
}

function errorText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

export default function Transactions() {
  const [month, setMonth] = useState(currentMonth)
  const { start, end } = monthRange(month)
  const [editing, setEditing] = useState<Transaction | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [selectedIds, setSelectedIds] = useState<Set<number>>(() => new Set())
  const selectAllRef = useRef<HTMLInputElement>(null)
  const refresh = useRefreshFinance()

  const accounts = useAccounts()
  const categories = useCategories()
  const list = useQuery({
    queryKey: ['transactions', start, end],
    queryFn: () => api.transactions(start, end),
  })

  const accountName = useMemo(
    () => new Map(accounts.data?.map((account) => [account.id, account.name])),
    [accounts.data],
  )
  const categoryById = useMemo(
    () => new Map(categories.data?.map((category) => [category.id, category])),
    [categories.data],
  )

  // A seleção só considera o que está na tela (um lançamento excluído some dela).
  const rows = list.data ?? []
  const selected = rows.filter((transaction) => selectedIds.has(transaction.id))
  const allSelected = rows.length > 0 && selected.length === rows.length
  const someSelected = selected.length > 0 && !allSelected

  useEffect(() => {
    if (selectAllRef.current) selectAllRef.current.indeterminate = someSelected
  }, [someSelected])

  function changeMonth(next: YearMonth) {
    setMonth(next)
    setSelectedIds(new Set())
    setNotice(null)
  }

  function toggle(id: number, checked: boolean) {
    setSelectedIds((current) => {
      const next = new Set(current)
      if (checked) next.add(id)
      else next.delete(id)
      return next
    })
  }

  function toggleAll() {
    setSelectedIds(allSelected ? new Set() : new Set(rows.map((transaction) => transaction.id)))
  }

  const update = useMutation({
    mutationFn: ({ id, input }: { id: number; input: TransactionInput }) =>
      api.updateTransaction(id, input),
    onSuccess: refresh,
  })
  const remove = useMutation({
    mutationFn: (id: number) => api.deleteTransaction(id),
    onSuccess: refresh,
    onError: (err) => setMessage(errorText(err, 'Não foi possível excluir.')),
  })
  const bulkDelete = useMutation({
    mutationFn: (ids: number[]) => api.bulkDeleteTransactions(ids),
    onSuccess: (result) => {
      setSelectedIds(new Set())
      setNotice(`${result.affected} lançamento(s) excluído(s).`)
    },
    onError: (err) => setMessage(errorText(err, 'Não foi possível excluir.')),
    onSettled: refresh,
  })
  const bulkUpdate = useMutation({
    mutationFn: (changes: { category_id?: number; account_id?: number }) =>
      api.bulkUpdateTransactions(
        selected.map((transaction) => transaction.id),
        changes,
      ),
    onSuccess: (result) => setNotice(`${result.affected} lançamento(s) atualizado(s).`),
    onError: (err) => setMessage(errorText(err, 'Não foi possível atualizar.')),
    onSettled: refresh,
  })

  async function exportCsv() {
    setMessage(null)
    try {
      const blob = await api.exportCsv(start, end)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `extrato-${start}-${end}.csv`
      link.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setMessage(errorText(err, 'Não foi possível exportar.'))
    }
  }

  function confirmDelete(transaction: Transaction) {
    if (window.confirm('Excluir este lançamento? Essa ação não pode ser desfeita.')) {
      setMessage(null)
      remove.mutate(transaction.id)
    }
  }

  function confirmBulkDelete() {
    const count = selected.length
    if (window.confirm(`Excluir ${count} lançamento(s)? Essa ação não pode ser desfeita.`)) {
      setMessage(null)
      setNotice(null)
      bulkDelete.mutate(selected.map((transaction) => transaction.id))
    }
  }

  return (
    <section className="card" aria-labelledby="tx-title">
      <div className="section-head">
        <h2 id="tx-title">Lançamentos</h2>
        <MonthPicker value={month} onChange={changeMonth} />
        <div className="actions">
          <Link className="button-link" to="/import">
            Importar CSV
          </Link>
          <button type="button" onClick={exportCsv}>
            Exportar CSV
          </button>
        </div>
      </div>

      {message && (
        <p role="alert" className="error">
          {message}
        </p>
      )}
      {notice && (
        <p role="status" className="saved">
          {notice}
        </p>
      )}
      {list.isError && (
        <p role="alert" className="error">
          Não foi possível carregar os lançamentos.
        </p>
      )}
      {list.isPending && <p className="muted">Carregando…</p>}
      {list.data?.length === 0 && (
        <p className="muted">
          Nenhum lançamento neste mês. Você pode lançar pelo Resumo ou{' '}
          <Link to="/import">importar o extrato do banco</Link>.
        </p>
      )}

      {selected.length > 0 && accounts.data && categories.data && (
        <BulkBar
          selected={selected}
          accounts={accounts.data}
          categories={categories.data}
          busy={bulkDelete.isPending || bulkUpdate.isPending}
          onApply={(changes) => {
            setMessage(null)
            setNotice(null)
            bulkUpdate.mutate(changes)
          }}
          onDelete={confirmBulkDelete}
          onClear={() => setSelectedIds(new Set())}
        />
      )}

      {rows.length > 0 && (
        <div className="table-wrap">
          <table className="tx-table">
            <thead>
              <tr>
                <th className="check-cell">
                  <input
                    ref={selectAllRef}
                    type="checkbox"
                    aria-label={`Selecionar todos os ${rows.length} lançamentos do mês`}
                    checked={allSelected}
                    onChange={toggleAll}
                  />
                </th>
                <th>Data</th>
                <th>Descrição</th>
                <th>Categoria</th>
                <th>Conta</th>
                <th className="num">Valor</th>
                <th className="actions-cell">
                  <span className="sr-only">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((transaction) => {
                const category = categoryById.get(transaction.category_id)
                const signed = transaction.type === 'income' ? transaction.amount_cents : -transaction.amount_cents
                const isSelected = selectedIds.has(transaction.id)
                const label = transaction.description ?? category?.name ?? 'lançamento'
                return (
                  <tr key={transaction.id} className={isSelected ? 'selected' : undefined}>
                    <td className="check-cell">
                      <input
                        type="checkbox"
                        aria-label={`Selecionar ${label} de ${formatDateBR(transaction.date)}`}
                        checked={isSelected}
                        onChange={(e) => toggle(transaction.id, e.target.checked)}
                      />
                    </td>
                    <td>{formatDateBR(transaction.date)}</td>
                    <td>
                      {transaction.description ?? <span className="muted">—</span>}
                      {transaction.recurring_rule_id !== null && <span className="badge">recorrente</span>}
                      {transaction.external_id && <span className="badge">importado</span>}
                      {transaction.debt_id !== null && <span className="badge">dívida</span>}
                    </td>
                    <td>
                      <span className="dot" style={{ background: category?.color ?? '#808080' }} />
                      {category?.name ?? '—'}
                    </td>
                    <td>{accountName.get(transaction.account_id) ?? '—'}</td>
                    <td className={`num ${signed > 0 ? 'positive' : 'negative'}`}>{formatBRL(signed)}</td>
                    <td className="actions-cell">
                      <div className="row-actions">
                        <button
                          type="button"
                          className="btn-small"
                          aria-label={`Editar ${label}`}
                          onClick={() => setEditing(transaction)}
                        >
                          Editar
                        </button>
                        <button
                          type="button"
                          className="btn-small btn-danger"
                          aria-label={`Excluir ${label}`}
                          onClick={() => confirmDelete(transaction)}
                        >
                          Excluir
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {editing && accounts.data && categories.data && (
        <EditDialog
          transaction={editing}
          accounts={accounts.data}
          categories={categories.data}
          onSubmit={async (input) => {
            await update.mutateAsync({ id: editing.id, input })
          }}
          onClose={() => setEditing(null)}
        />
      )}
    </section>
  )
}
