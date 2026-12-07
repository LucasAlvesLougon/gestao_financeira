import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Account, Category } from '../types'
import TransactionForm from './TransactionForm'

const accounts: Account[] = [
  { id: 1, name: 'Conta Corrente', initial_balance_cents: 0 },
  { id: 2, name: 'Carteira', initial_balance_cents: 0 },
]
const categories: Category[] = [
  { id: 10, name: 'Alimentação', type: 'expense', color: '#ef6c00' },
  { id: 11, name: 'Lazer', type: 'expense', color: '#c2185b' },
  { id: 20, name: 'Salário', type: 'income', color: '#2e7d32' },
]

function setup(onSubmit = vi.fn().mockResolvedValue(undefined), accountList = accounts) {
  render(
    <MemoryRouter>
      <TransactionForm
        accounts={accountList}
        categories={categories}
        submitLabel="Lançar"
        onSubmit={onSubmit}
      />
    </MemoryRouter>,
  )
  return { onSubmit, user: userEvent.setup() }
}

beforeEach(() => {
  localStorage.clear()
})

describe('TransactionForm', () => {
  it('lança uma despesa só digitando o valor e apertando Enter', async () => {
    const { onSubmit, user } = setup()

    await user.type(screen.getByLabelText(/valor/i), '1050{Enter}')

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    const sent = onSubmit.mock.calls[0][0]
    expect(sent).toMatchObject({
      amount_cents: 1050,
      type: 'expense',
      account_id: 1,
      category_id: 10,
      description: null,
    })
    expect(Number.isInteger(sent.amount_cents)).toBe(true)
    expect(sent.date).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  })

  it('mostra o valor formatado enquanto digita', async () => {
    const { user } = setup()
    const amount = screen.getByLabelText(/valor/i)

    await user.type(amount, '1050')

    expect(amount).toHaveValue('10,50')
  })

  it('limpa o valor depois de lançar e mantém conta e categoria para o próximo', async () => {
    const { onSubmit, user } = setup()
    await user.selectOptions(screen.getByLabelText('Categoria'), 'Lazer')
    await user.selectOptions(screen.getByLabelText('Conta'), 'Carteira')

    await user.type(screen.getByLabelText(/valor/i), '500{Enter}')

    await waitFor(() => expect(onSubmit).toHaveBeenCalled())
    await waitFor(() => expect(screen.getByLabelText(/valor/i)).toHaveValue(''))
    expect(screen.getByLabelText('Categoria')).toHaveValue('11')
    expect(screen.getByLabelText('Conta')).toHaveValue('2')
    expect(screen.getByLabelText(/valor/i)).toHaveFocus()
  })

  it('não envia valor zero', async () => {
    const { onSubmit, user } = setup()

    await user.click(screen.getByRole('button', { name: 'Lançar' }))

    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent(/maior que zero/i)
  })

  it('trocar para Receita mostra só categorias de receita', async () => {
    const { onSubmit, user } = setup()

    await user.click(screen.getByRole('radio', { name: 'Receita' }))

    const options = screen.getAllByRole('option').map((option) => option.textContent)
    expect(options).toContain('Salário')
    expect(options).not.toContain('Alimentação')

    await user.type(screen.getByLabelText(/valor/i), '300000{Enter}')
    await waitFor(() => expect(onSubmit).toHaveBeenCalled())
    expect(onSubmit.mock.calls[0][0]).toMatchObject({ type: 'income', category_id: 20, amount_cents: 300000 })
  })

  it('mostra o erro da API sem perder o que foi digitado', async () => {
    const failing = vi.fn().mockRejectedValue(new Error('falhou'))
    const { user } = setup(failing)

    await user.type(screen.getByLabelText(/valor/i), '1000{Enter}')

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByLabelText(/valor/i)).toHaveValue('10,00')
  })

  it('sem contas, orienta a criar uma antes de lançar', () => {
    setup(undefined, [])

    expect(screen.getByRole('link', { name: /cadastros/i })).toHaveAttribute('href', '/settings')
    expect(screen.queryByRole('button', { name: 'Lançar' })).not.toBeInTheDocument()
  })
})
