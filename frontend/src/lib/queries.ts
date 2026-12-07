import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './api'

export function useAccounts() {
  return useQuery({ queryKey: ['accounts'], queryFn: api.accounts })
}

export function useCategories() {
  return useQuery({ queryKey: ['categories'], queryFn: api.categories })
}

// Todo lançamento muda saldo, resumo do mês, gráfico e extrato de uma vez.
const FINANCE_KEYS = ['balance', 'summary', 'byCategory', 'history', 'transactions']

export function useRefreshFinance() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all(FINANCE_KEYS.map((key) => queryClient.invalidateQueries({ queryKey: [key] })))
}
