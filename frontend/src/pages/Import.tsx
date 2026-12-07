import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import { formatDateBR } from '../lib/dates'
import { formatBRL } from '../lib/money'
import { useAccounts, useCategories, useRefreshFinance } from '../lib/queries'
import type { Category, ImportPreview, ImportResult, TransactionType } from '../types'

const FORMAT_LABELS: Record<ImportPreview['format'], string> = {
  nubank_card: 'Fatura do cartão Nubank',
  nubank_account: 'Extrato da conta Nubank',
  generic: 'CSV genérico',
}

interface RowState {
  selected: boolean
  categoryId: number | null // null = usa a categoria padrão do tipo
}

function errorText(err: unknown): string {
  return err instanceof ApiError ? err.message : 'Não foi possível concluir a operação.'
}

function CategorySelect({
  categories,
  type,
  value,
  onChange,
  label,
}: {
  categories: Category[]
  type: TransactionType
  value: number | undefined
  onChange: (id: number) => void
  label: string
}) {
  return (
    <select aria-label={label} value={value ?? ''} onChange={(e) => onChange(Number(e.target.value))}>
      {categories
        .filter((category) => category.type === type)
        .map((category) => (
          <option key={category.id} value={category.id}>
            {category.name}
          </option>
        ))}
    </select>
  )
}

export default function Import() {
  const accounts = useAccounts()
  const categories = useCategories()
  const refreshFinance = useRefreshFinance()

  const [accountId, setAccountId] = useState<number | undefined>()
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<ImportPreview | null>(null)
  const [rows, setRows] = useState<Record<string, RowState>>({})
  const [defaults, setDefaults] = useState<Partial<Record<TransactionType, number>>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ImportResult | null>(null)

  const allCategories = categories.data ?? []
  const selectedAccount = accountId ?? accounts.data?.[0]?.id
  const firstOfType = (type: TransactionType) =>
    allCategories.find((category) => category.type === type)?.id
  const defaultFor = (type: TransactionType) => defaults[type] ?? firstOfType(type)

  async function handlePreview(event: FormEvent) {
    event.preventDefault()
    if (!file || selectedAccount === undefined) return
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      const data = await api.previewImport(selectedAccount, file)
      setPreview(data)
      setRows(
        Object.fromEntries(
          data.rows.map((row) => [
            row.external_id,
            { selected: row.selected, categoryId: row.suggested_category_id },
          ]),
        ),
      )
    } catch (err) {
      setPreview(null)
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  function updateRow(externalId: string, patch: Partial<RowState>) {
    setRows((current) => ({ ...current, [externalId]: { ...current[externalId], ...patch } }))
  }

  const importable = preview?.rows.filter((row) => !row.duplicate) ?? []
  const chosen = importable.filter((row) => rows[row.external_id]?.selected)
  const totalExpense = chosen
    .filter((row) => row.type === 'expense')
    .reduce((sum, row) => sum + row.amount_cents, 0)
  const totalIncome = chosen
    .filter((row) => row.type === 'income')
    .reduce((sum, row) => sum + row.amount_cents, 0)
  const allChosen = importable.length > 0 && chosen.length === importable.length

  function toggleAll() {
    setRows((current) => {
      const next = { ...current }
      for (const row of importable) {
        next[row.external_id] = { ...next[row.external_id], selected: !allChosen }
      }
      return next
    })
  }

  async function handleCommit() {
    if (!preview || selectedAccount === undefined || chosen.length === 0) return
    const payload = chosen.map((row) => ({
      date: row.date,
      description: row.description,
      amount_cents: row.amount_cents,
      type: row.type,
      category_id: rows[row.external_id]?.categoryId ?? defaultFor(row.type) ?? 0,
      external_id: row.external_id,
    }))
    if (payload.some((row) => row.category_id === 0)) {
      setError('Crie ao menos uma categoria de despesa e uma de receita em Cadastros.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      setResult(await api.commitImport(selectedAccount, payload))
      setPreview(null)
      setFile(null)
      await refreshFinance()
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  if (accounts.data?.length === 0) {
    return (
      <section className="card">
        <h2>Importar extrato</h2>
        <p className="muted">
          Crie primeiro a conta que vai receber os lançamentos (ex.: “Cartão Nubank”) em{' '}
          <Link to="/settings">Cadastros</Link>.
        </p>
      </section>
    )
  }

  return (
    <>
      <section className="card" aria-labelledby="import-title">
        <h2 id="import-title">Importar extrato</h2>
        <p className="muted">
          Envie o CSV exportado pelo app do banco: a fatura do cartão Nubank, o extrato da conta
          Nubank ou qualquer CSV com data, descrição e valor. Você revisa tudo antes de lançar, e o
          mesmo arquivo pode ser enviado de novo sem duplicar.
        </p>

        <form className="inline-form" onSubmit={handlePreview}>
          <label>
            Conta que recebe os lançamentos
            <select
              value={selectedAccount ?? ''}
              onChange={(e) => {
                setAccountId(Number(e.target.value))
                setPreview(null)
              }}
            >
              {accounts.data?.map((account) => (
                <option key={account.id} value={account.id}>
                  {account.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Arquivo CSV
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null)
                setPreview(null)
                setResult(null)
              }}
            />
          </label>
          <button type="submit" className="primary" disabled={!file || busy}>
            {busy && !preview ? 'Lendo…' : 'Ler arquivo'}
          </button>
        </form>

        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {result && (
          <p role="status" className="saved">
            {result.created} lançamento(s) importado(s)
            {result.skipped_duplicates > 0 && `, ${result.skipped_duplicates} já existiam`}.{' '}
            <Link to="/transactions">Ver lançamentos</Link>
          </p>
        )}
      </section>

      {preview && (
        <section className="card" aria-labelledby="preview-title">
          <div className="section-head">
            <h2 id="preview-title">Prévia · {FORMAT_LABELS[preview.format]}</h2>
          </div>

          <div className="import-summary">
            <span>
              <strong>{chosen.length}</strong> de {preview.rows.length} linha(s) selecionada(s)
            </span>
            <span className="negative">Despesas {formatBRL(totalExpense)}</span>
            <span className="positive">Receitas {formatBRL(totalIncome)}</span>
            {preview.rows.length - importable.length > 0 && (
              <span className="muted">{preview.rows.length - importable.length} já importada(s)</span>
            )}
          </div>

          <div className="inline-form">
            <label>
              Categoria padrão das despesas
              <CategorySelect
                label="Categoria padrão das despesas"
                categories={allCategories}
                type="expense"
                value={defaultFor('expense')}
                onChange={(id) => setDefaults((d) => ({ ...d, expense: id }))}
              />
            </label>
            <label>
              Categoria padrão das receitas
              <CategorySelect
                label="Categoria padrão das receitas"
                categories={allCategories}
                type="income"
                value={defaultFor('income')}
                onChange={(id) => setDefaults((d) => ({ ...d, income: id }))}
              />
            </label>
          </div>
          <p className="muted hint">
            Linhas com descrição já lançada antes vêm com a mesma categoria daquela vez.
          </p>

          {preview.errors.length > 0 && (
            <details className="import-errors">
              <summary>{preview.errors.length} linha(s) não puderam ser lidas</summary>
              <ul>
                {preview.errors.map((item) => (
                  <li key={item.line}>
                    Linha {item.line}: {item.message}
                  </li>
                ))}
              </ul>
            </details>
          )}

          <div className="table-wrap">
            <table className="import-table">
              <thead>
                <tr>
                  <th>
                    <input
                      type="checkbox"
                      aria-label="Selecionar todas"
                      checked={allChosen}
                      onChange={toggleAll}
                      disabled={importable.length === 0}
                    />
                  </th>
                  <th>Data</th>
                  <th>Descrição</th>
                  <th>Categoria</th>
                  <th className="num">Valor</th>
                </tr>
              </thead>
              <tbody>
                {preview.rows.map((row) => {
                  const state = rows[row.external_id]
                  const signed = row.type === 'income' ? row.amount_cents : -row.amount_cents
                  return (
                    <tr key={row.external_id} className={row.duplicate || !state?.selected ? 'dimmed' : ''}>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Importar ${row.description}`}
                          checked={!row.duplicate && Boolean(state?.selected)}
                          disabled={row.duplicate}
                          onChange={(e) => updateRow(row.external_id, { selected: e.target.checked })}
                        />
                      </td>
                      <td>{formatDateBR(row.date)}</td>
                      <td>
                        {row.description || <span className="muted">—</span>}
                        {row.duplicate && <span className="badge">já importado</span>}
                        {!row.duplicate && row.skip_reason && (
                          <>
                            <span className="badge">ignorado</span>
                            <small className="muted skip-reason">{row.skip_reason}</small>
                          </>
                        )}
                      </td>
                      <td>
                        {row.duplicate ? (
                          <span className="muted">—</span>
                        ) : (
                          <CategorySelect
                            label={`Categoria de ${row.description}`}
                            categories={allCategories}
                            type={row.type}
                            value={state?.categoryId ?? defaultFor(row.type)}
                            onChange={(id) => updateRow(row.external_id, { categoryId: id })}
                          />
                        )}
                      </td>
                      <td className={`num ${signed > 0 ? 'positive' : 'negative'}`}>{formatBRL(signed)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          <div className="form-actions import-actions">
            <button type="button" className="primary" onClick={handleCommit} disabled={busy || chosen.length === 0}>
              {busy ? 'Importando…' : `Importar ${chosen.length} lançamento(s)`}
            </button>
            <button type="button" onClick={() => setPreview(null)} disabled={busy}>
              Cancelar
            </button>
          </div>
        </section>
      )}
    </>
  )
}
