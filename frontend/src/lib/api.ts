import type {
  Account,
  BalanceReport,
  Category,
  CategoryExpense,
  Debt,
  DebtInput,
  DebtPaymentInput,
  GenerationResult,
  ImportCommitRow,
  ImportPreview,
  ImportResult,
  MonthlySummary,
  RecurringRule,
  RecurringRuleInput,
  Transaction,
  TransactionInput,
  TransactionType,
  UpcomingItem,
  User,
} from '../types'

// Em desenvolvimento o Vite repassa /api para o backend (ver vite.config.ts).
// Em produção, defina VITE_API_URL com o endereço público da API.
const BASE_URL: string = import.meta.env.VITE_API_URL ?? '/api'
const TOKEN_KEY = 'gf_token'

// O token fica no localStorage: simples e sobrevive ao recarregar a página, mas
// qualquer script injetado (XSS) conseguiria lê-lo. Por isso o app não usa
// innerHTML e o backend limita a validade do token.
export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    // armazenamento indisponível (modo privado): a sessão dura só até recarregar
  }
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

let onUnauthorized: (() => void) | null = null

/** Chamado quando uma requisição autenticada recebe 401 (token expirado ou inválido). */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler
}

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return 'Dados inválidos. Confira os campos e tente novamente.'
  if (status === 429) return 'Muitas tentativas. Aguarde um pouco e tente de novo.'
  if (status >= 500) return 'O servidor teve um problema. Tente novamente em instantes.'
  return 'Não foi possível concluir a operação.'
}

interface RequestOptions {
  method?: string
  json?: unknown
  form?: Record<string, string>
  multipart?: FormData
  authenticated?: boolean
}

async function send(path: string, options: RequestOptions = {}): Promise<Response> {
  const { method = 'GET', json, form, multipart, authenticated = true } = options
  const headers: Record<string, string> = {}
  let body: BodyInit | undefined

  if (json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(json)
  } else if (form) {
    body = new URLSearchParams(form)
  } else if (multipart) {
    body = multipart // o navegador define o Content-Type com o boundary
  }

  const token = getToken()
  if (authenticated && token) headers.Authorization = `Bearer ${token}`

  let response: Response
  try {
    response = await fetch(`${BASE_URL}${path}`, { method, headers, body })
  } catch {
    throw new ApiError(0, 'Sem conexão com o servidor. Verifique sua internet.')
  }

  if (!response.ok) {
    const parsed = await response.json().catch(() => null)
    if (response.status === 401 && authenticated) onUnauthorized?.()
    throw new ApiError(response.status, errorMessage(response.status, parsed))
  }
  return response
}

async function request<T>(path: string, options?: RequestOptions): Promise<T> {
  const response = await send(path, options)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined) search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

export const api = {
  // autenticação
  async login(email: string, password: string): Promise<string> {
    const data = await request<{ access_token: string }>('/auth/login', {
      method: 'POST',
      form: { username: email, password },
      authenticated: false,
    })
    return data.access_token
  },
  register: (email: string, password: string) =>
    request<User>('/auth/register', {
      method: 'POST',
      json: { email, password },
      authenticated: false,
    }),
  authConfig: () =>
    request<{ registration_open: boolean }>('/auth/config', { authenticated: false }),
  me: () => request<User>('/auth/me'),

  // contas
  accounts: () => request<Account[]>('/accounts'),
  createAccount: (name: string, initialBalanceCents: number) =>
    request<Account>('/accounts', {
      method: 'POST',
      json: { name, initial_balance_cents: initialBalanceCents },
    }),
  renameAccount: (id: number, name: string) =>
    request<Account>(`/accounts/${id}`, { method: 'PATCH', json: { name } }),
  deleteAccount: (id: number) => request<void>(`/accounts/${id}`, { method: 'DELETE' }),

  // categorias
  categories: () => request<Category[]>('/categories'),
  createCategory: (name: string, type: TransactionType, color: string) =>
    request<Category>('/categories', { method: 'POST', json: { name, type, color } }),
  deleteCategory: (id: number) => request<void>(`/categories/${id}`, { method: 'DELETE' }),

  // transações
  transactions: (start?: string, end?: string) =>
    request<Transaction[]>(`/transactions${query({ start, end })}`),
  createTransaction: (data: TransactionInput) =>
    request<Transaction>('/transactions', { method: 'POST', json: data }),
  updateTransaction: (id: number, data: TransactionInput) =>
    request<Transaction>(`/transactions/${id}`, { method: 'PUT', json: data }),
  deleteTransaction: (id: number) => request<void>(`/transactions/${id}`, { method: 'DELETE' }),
  bulkDeleteTransactions: (ids: number[]) =>
    request<{ affected: number }>('/transactions/bulk-delete', { method: 'POST', json: { ids } }),
  bulkUpdateTransactions: (
    ids: number[],
    changes: { category_id?: number; account_id?: number },
  ) =>
    request<{ affected: number }>('/transactions/bulk', {
      method: 'PATCH',
      json: { ids, ...changes },
    }),

  // relatórios
  balance: () => request<BalanceReport>('/reports/balance'),
  monthlySummary: (year: number, month: number) =>
    request<MonthlySummary>(`/reports/monthly-summary${query({ year, month })}`),
  monthlyHistory: (year: number, month: number, months: number) =>
    request<MonthlySummary[]>(`/reports/monthly-history${query({ year, month, months })}`),
  expensesByCategory: (start: string, end: string) =>
    request<CategoryExpense[]>(`/reports/expenses-by-category${query({ start, end })}`),

  // despesas e receitas recorrentes
  recurringRules: () => request<RecurringRule[]>('/recurring-rules'),
  createRecurringRule: (data: RecurringRuleInput) =>
    request<RecurringRule>('/recurring-rules', { method: 'POST', json: data }),
  updateRecurringRule: (id: number, data: RecurringRuleInput, applyToExisting = false) =>
    request<RecurringRule>(
      `/recurring-rules/${id}${query({ apply_to_existing: applyToExisting ? 'true' : undefined })}`,
      { method: 'PUT', json: data },
    ),
  deleteRecurringRule: (id: number) =>
    request<void>(`/recurring-rules/${id}`, { method: 'DELETE' }),
  upcomingRecurring: (year: number, month: number) =>
    request<UpcomingItem[]>(`/recurring-rules/upcoming${query({ year, month })}`),
  generateRecurring: (year: number, month: number) =>
    request<GenerationResult>(`/recurring-rules/generate${query({ year, month })}`, {
      method: 'POST',
    }),

  // dívidas
  debts: () => request<Debt[]>('/debts'),
  createDebt: (data: DebtInput) => request<Debt>('/debts', { method: 'POST', json: data }),
  updateDebt: (id: number, data: DebtInput) =>
    request<Debt>(`/debts/${id}`, { method: 'PUT', json: data }),
  deleteDebt: (id: number) => request<void>(`/debts/${id}`, { method: 'DELETE' }),
  debtPayments: (id: number) => request<Transaction[]>(`/debts/${id}/payments`),
  payDebt: (id: number, data: DebtPaymentInput) =>
    request<Transaction>(`/debts/${id}/payments`, { method: 'POST', json: data }),

  // importação de extrato (CSV)
  previewImport: (accountId: number, file: File) => {
    const data = new FormData()
    data.append('account_id', String(accountId))
    data.append('file', file)
    return request<ImportPreview>('/imports/preview', { method: 'POST', multipart: data })
  },
  commitImport: (accountId: number, rows: ImportCommitRow[]) =>
    request<ImportResult>('/imports/commit', {
      method: 'POST',
      json: { account_id: accountId, rows },
    }),

  // exportação (o token vai no cabeçalho, então o download passa por fetch)
  async exportCsv(start: string, end: string): Promise<Blob> {
    const response = await send(`/export/transactions.csv${query({ start, end })}`)
    return response.blob()
  },
}
