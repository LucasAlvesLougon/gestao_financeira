import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './api'

export function useAccounts() {
  return useQuery({ queryKey: ['accounts'], queryFn: api.accounts })
}

export function useCategories() {
  return useQuery({ queryKey: ['categories'], queryFn: api.categories })
}

// Todo lançamento muda saldo, resumo do mês, gráficos, extrato e, se for o
// pagamento de uma dívida, o progresso dela. Tudo é recarregado de uma vez.
const FINANCE_KEYS = [
  'balance',
  'summary',
  'byCategory',
  'history',
  'upcoming',
  'transactions',
  'debts',
  'debtPayments',
  'categories', // o primeiro pagamento de dívida cria a categoria "Dívidas"
]

export function useRefreshFinance() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all(FINANCE_KEYS.map((key) => queryClient.invalidateQueries({ queryKey: [key] })))
}
