export type TransactionType = 'income' | 'expense'

export interface Account {
  id: number
  name: string
  initial_balance_cents: number
}

export interface Category {
  id: number
  name: string
  type: TransactionType
  color: string
}

export interface Transaction {
  id: number
  amount_cents: number
  date: string // AAAA-MM-DD
  type: TransactionType
  description: string | null
  account_id: number
  category_id: number
  recurring_rule_id: number | null
  external_id: string | null
  debt_id: number | null
}

export interface TransactionInput {
  amount_cents: number
  date: string
  type: TransactionType
  description: string | null
  account_id: number
  category_id: number
}

export interface AccountBalance {
  account_id: number
  name: string
  balance_cents: number
}

export interface BalanceReport {
  total_balance_cents: number
  accounts: AccountBalance[]
}

export interface MonthlySummary {
  year: number
  month: number
  income_cents: number
  expense_cents: number
  balance_cents: number
}

export interface CategoryExpense {
  category_id: number
  name: string
  color: string
  total_cents: number
}

export interface User {
  id: number
  email: string
}

export interface RecurringRule {
  id: number
  amount_cents: number
  type: TransactionType
  description: string | null
  day_of_month: number
  start_date: string
  end_date: string | null
  active: boolean
  account_id: number
  category_id: number
}

export type RecurringRuleInput = Omit<RecurringRule, 'id'>

export interface GenerationResult {
  year: number
  month: number
  created: number
}

export interface ImportPreviewRow {
  line: number
  date: string
  description: string
  amount_cents: number
  type: TransactionType
  external_id: string
  duplicate: boolean
  selected: boolean
  skip_reason: string | null
  suggested_category_id: number | null
}

export interface ImportPreview {
  format: 'nubank_card' | 'nubank_account' | 'generic'
  rows: ImportPreviewRow[]
  errors: { line: number; message: string }[]
}

export interface ImportCommitRow {
  date: string
  description: string
  amount_cents: number
  type: TransactionType
  category_id: number
  external_id: string
}

export interface ImportResult {
  created: number
  skipped_duplicates: number
}

export type DebtStatus = 'active' | 'overdue' | 'paid'

export interface Debt {
  id: number
  name: string
  creditor: string | null
  total_cents: number
  paid_before_cents: number
  start_date: string
  target_date: string | null
  paid_cents: number
  remaining_cents: number
  progress_bp: number // 10000 = 100%
  payments_count: number
  last_payment_date: string | null
  months_left: number | null
  suggested_monthly_cents: number | null
  status: DebtStatus
}

export interface DebtInput {
  name: string
  creditor: string | null
  total_cents: number
  paid_before_cents: number
  start_date: string
  target_date: string | null
}

export interface DebtPaymentInput {
  amount_cents: number
  date: string
  account_id: number
  category_id: number | null
  description: string | null
}

export interface UpcomingItem {
  rule_id: number
  description: string | null
  type: TransactionType
  amount_cents: number
  date: string
  category_id: number
  account_id: number
}
