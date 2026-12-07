import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { Account, Category, Transaction } from '../types'
import BulkBar from './BulkBar'

const accounts: Account[] = [
  { id: 1, name: 'Conta', initial_balance_cents: 0 },
  { id: 2, name: 'Carteira', initial_balance_cents: 0 },
]
const categories: Category[] = [
  { id: 10, name: 'Alimentação', type: 'expense', color: '#000000' },
  { id: 11, name: 'Lazer', type: 'expense', color: '#000000' },
  { id: 20, name: 'Salário', type: 'income', color: '#000000' },
]

function tx(id: number, type: 'income' | 'expense', amount: number): Transaction {
  return {
    id,
    amount_cents: amount,
    date: '2026-11-10',
    type,
    description: null,
    account_id: 1,
    category_id: type === 'expense' ? 10 : 20,
    recurring_rule_id: null,
    external_id: null,
    debt_id: null,
  }
}

function setup(selected: Transaction[]) {
  const handlers = { onApply: vi.fn(), onDelete: vi.fn(), onClear: vi.fn() }
  render(
    <BulkBar selected={selected} accounts={accounts} categories={categories} busy={false} {...handlers} />,
  )
  return { ...handlers, user: userEvent.setup() }
}

describe('BulkBar', () => {
  it('mostra a quantidade e o total com sinal', () => {
    setup([tx(1, 'expense', 1050), tx(2, 'expense', 950), tx(3, 'income', 500)])

    expect(screen.getByText('3')).toBeInTheDocument()
    expect(screen.getByText('-R$ 15,00')).toBeInTheDocument()
  })

  it('troca a categoria só com categorias do mesmo tipo', async () => {
    const { onApply, user } = setup([tx(1, 'expense', 100), tx(2, 'expense', 200)])
    const select = screen.getByLabelText('Nova categoria')

    const options = [...select.querySelectorAll('option')].map((option) => option.textContent)
    expect(options).toEqual(['Trocar categoria…', 'Alimentação', 'Lazer'])

    await user.selectOptions(select, 'Lazer')
    await user.click(screen.getByRole('button', { name: 'Aplicar' }))

    expect(onApply).toHaveBeenCalledWith({ category_id: 11 })
  })

  it('com despesas e receitas misturadas, não deixa trocar a categoria', async () => {
    const { onApply, user } = setup([tx(1, 'expense', 100), tx(2, 'income', 200)])

    expect(screen.getByLabelText('Nova categoria')).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Aplicar' })).toBeDisabled()

    await user.selectOptions(screen.getByLabelText('Nova conta'), 'Carteira')
    await user.click(screen.getByRole('button', { name: 'Aplicar' }))

    expect(onApply).toHaveBeenCalledWith({ account_id: 2 })
  })

  it('excluir e limpar chamam as ações certas', async () => {
    const { onDelete, onClear, user } = setup([tx(1, 'expense', 100)])

    await user.click(screen.getByRole('button', { name: 'Excluir selecionados' }))
    await user.click(screen.getByRole('button', { name: 'Limpar seleção' }))

    expect(onDelete).toHaveBeenCalledTimes(1)
    expect(onClear).toHaveBeenCalledTimes(1)
  })
})
