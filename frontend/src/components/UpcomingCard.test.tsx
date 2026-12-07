import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Category, UpcomingItem } from '../types'
import UpcomingCard from './UpcomingCard'

const categories: Category[] = [{ id: 1, name: 'Internet', type: 'expense', color: '#123456' }]
const internet: UpcomingItem = {
  rule_id: 1,
  description: 'Internet Pessoal',
  type: 'expense',
  amount_cents: 3500,
  date: '2026-12-23',
  category_id: 1,
  account_id: 1,
}

describe('UpcomingCard', () => {
  it('lista o que vai vencer e calcula o saldo previsto sem float', () => {
    render(
      <UpcomingCard
        items={[internet, { ...internet, rule_id: 2, description: 'Bônus', type: 'income', amount_cents: 10001 }]}
        categories={categories}
        month={{ year: 2026, month: 12 }}
        monthBalanceCents={100_000}
      />,
    )

    expect(screen.getByText(/A vencer em dezembro de 2026/)).toBeInTheDocument()
    expect(screen.getByText('-R$ 35,00')).toBeInTheDocument()
    // 1.000,00 - 35,00 + 100,01
    expect(screen.getByText('R$ 1.065,01')).toBeInTheDocument()
  })

  it('não aparece quando não há nada a vencer', () => {
    const { container } = render(
      <UpcomingCard items={[]} categories={categories} month={{ year: 2026, month: 12 }} monthBalanceCents={0} />,
    )

    expect(container).toBeEmptyDOMElement()
  })
})
