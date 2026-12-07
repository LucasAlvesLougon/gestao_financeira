import type { Ref } from 'react'
import { digitsToCents, formatNumber } from '../lib/money'

interface Props {
  value: number // centavos
  onChange: (cents: number) => void
  id?: string
  ref?: Ref<HTMLInputElement>
  autoFocus?: boolean
  'aria-label'?: string
}

/**
 * Valor "estilo caixa eletrônico": digitar 1, 0, 5, 0 resulta em 10,50.
 * Não precisa de vírgula nem de ponto, o que deixa o lançamento mais rápido.
 */
export default function AmountInput({ value, onChange, ...rest }: Props) {
  return (
    <input
      {...rest}
      className="amount-input"
      inputMode="numeric"
      autoComplete="off"
      placeholder="0,00"
      value={value === 0 ? '' : formatNumber(value)}
      onChange={(event) => onChange(digitsToCents(event.target.value))}
    />
  )
}
