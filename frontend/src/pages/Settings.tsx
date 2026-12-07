import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import type { FormEvent } from 'react'
import AmountInput from '../components/AmountInput'
import { api, ApiError } from '../lib/api'
import { formatBRL } from '../lib/money'
import { useAccounts, useCategories, useRefreshFinance } from '../lib/queries'
import type { TransactionType } from '../types'

function errorText(err: unknown): string {
  return err instanceof ApiError ? err.message : 'Não foi possível concluir a operação.'
}

function AccountsSection() {
  const queryClient = useQueryClient()
  const refresh = useRefreshFinance()
  const accounts = useAccounts()
  const [name, setName] = useState('')
  const [initial, setInitial] = useState(0)
  const [message, setMessage] = useState<string | null>(null)

  const onSettled = async () => {
    await queryClient.invalidateQueries({ queryKey: ['accounts'] })
    await refresh()
  }
  const create = useMutation({
    mutationFn: () => api.createAccount(name.trim(), initial),
    onSuccess: () => {
      setName('')
      setInitial(0)
      setMessage(null)
    },
    onError: (err) => setMessage(errorText(err)),
    onSettled,
  })
  const rename = useMutation({
    mutationFn: ({ id, newName }: { id: number; newName: string }) => api.renameAccount(id, newName),
    onError: (err) => setMessage(errorText(err)),
    onSettled,
  })
  const remove = useMutation({
    mutationFn: (id: number) => api.deleteAccount(id),
    onSuccess: () => setMessage(null),
    onError: (err) => setMessage(errorText(err)),
    onSettled,
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (name.trim()) create.mutate()
  }

  return (
    <section className="card" aria-labelledby="accounts-title">
      <h2 id="accounts-title">Contas</h2>
      <p className="muted">Onde o dinheiro está: conta corrente, carteira, cartão…</p>

      <ul className="list">
        {accounts.data?.map((account) => (
          <li key={account.id}>
            <span>
              {account.name} <span className="muted">(saldo inicial {formatBRL(account.initial_balance_cents)})</span>
            </span>
            <span className="actions">
              <button
                type="button"
                className="link-button"
                onClick={() => {
                  const newName = window.prompt('Novo nome da conta:', account.name)?.trim()
                  if (newName && newName !== account.name) rename.mutate({ id: account.id, newName })
                }}
              >
                Renomear
              </button>
              <button
                type="button"
                className="link-button danger"
                onClick={() => {
                  if (window.confirm(`Excluir a conta "${account.name}"?`)) remove.mutate(account.id)
                }}
              >
                Excluir
              </button>
            </span>
          </li>
        ))}
      </ul>

      <form className="inline-form" onSubmit={handleSubmit}>
        <label>
          Nome
          <input value={name} maxLength={255} required onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          Saldo inicial (R$)
          <AmountInput value={initial} onChange={setInitial} />
        </label>
        <button type="submit" className="primary" disabled={create.isPending}>
          Adicionar conta
        </button>
      </form>
      {message && (
        <p role="alert" className="error">
          {message}
        </p>
      )}
    </section>
  )
}

function CategoriesSection() {
  const queryClient = useQueryClient()
  const categories = useCategories()
  const [name, setName] = useState('')
  const [type, setType] = useState<TransactionType>('expense')
  const [color, setColor] = useState('#3b82f6')
  const [message, setMessage] = useState<string | null>(null)

  const create = useMutation({
    mutationFn: () => api.createCategory(name.trim(), type, color),
    onSuccess: () => {
      setName('')
      setMessage(null)
    },
    onError: (err) => setMessage(errorText(err)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['categories'] }),
  })
  const remove = useMutation({
    mutationFn: (id: number) => api.deleteCategory(id),
    onSuccess: () => setMessage(null),
    onError: (err) => setMessage(errorText(err)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['categories'] }),
  })

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (name.trim()) create.mutate()
  }

  const groups: { type: TransactionType; title: string }[] = [
    { type: 'expense', title: 'Despesas' },
    { type: 'income', title: 'Receitas' },
  ]

  return (
    <section className="card" aria-labelledby="categories-title">
      <h2 id="categories-title">Categorias</h2>

      {groups.map((group) => (
        <div key={group.type}>
          <h3>{group.title}</h3>
          <ul className="list">
            {categories.data
              ?.filter((category) => category.type === group.type)
              .map((category) => (
                <li key={category.id}>
                  <span>
                    <span className="dot" style={{ background: category.color }} />
                    {category.name}
                  </span>
                  <button
                    type="button"
                    className="link-button danger"
                    onClick={() => {
                      if (window.confirm(`Excluir a categoria "${category.name}"?`)) {
                        remove.mutate(category.id)
                      }
                    }}
                  >
                    Excluir
                  </button>
                </li>
              ))}
          </ul>
        </div>
      ))}

      <form className="inline-form" onSubmit={handleSubmit}>
        <label>
          Nome
          <input value={name} maxLength={100} required onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          Tipo
          <select value={type} onChange={(e) => setType(e.target.value as TransactionType)}>
            <option value="expense">Despesa</option>
            <option value="income">Receita</option>
          </select>
        </label>
        <label>
          Cor
          <input type="color" value={color} onChange={(e) => setColor(e.target.value)} />
        </label>
        <button type="submit" className="primary" disabled={create.isPending}>
          Adicionar categoria
        </button>
      </form>
      {message && (
        <p role="alert" className="error">
          {message}
        </p>
      )}
    </section>
  )
}

export default function Settings() {
  return (
    <>
      <AccountsSection />
      <CategoriesSection />
    </>
  )
}
