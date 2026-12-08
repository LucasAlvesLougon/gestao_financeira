import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../auth-context'
import { ApiError, api } from '../lib/api'

const MIN_PASSWORD_LENGTH = 8 // mesma regra do backend

export default function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { signIn, signUp } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const isRegister = mode === 'register'
  // Só esconde o cadastro quando o servidor diz que está fechado; se a consulta falhar,
  // mantém como antes (a recusa de verdade é do backend, que responde 403).
  const [registrationOpen, setRegistrationOpen] = useState(true)

  useEffect(() => {
    api
      .authConfig()
      .then((cfg) => setRegistrationOpen(cfg.registration_open))
      .catch(() => {})
  }, [])

  if (isRegister && !registrationOpen) {
    return (
      <main className="auth">
        <div className="card auth-card">
          <h1>Cadastro desativado</h1>
          <p className="muted">Este app é de uso pessoal e não aceita novas contas.</p>
          <p className="muted center">
            <Link to="/login">Entrar</Link>
          </p>
        </div>
      </main>
    )
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (isRegister && password.length < MIN_PASSWORD_LENGTH) {
      setError(`A senha precisa ter pelo menos ${MIN_PASSWORD_LENGTH} caracteres.`)
      return
    }
    setBusy(true)
    try {
      await (isRegister ? signUp : signIn)(email.trim(), password)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Algo deu errado. Tente novamente.')
      setBusy(false)
    }
  }

  return (
    <main className="auth">
      <form className="card auth-card" onSubmit={handleSubmit}>
        <h1>{isRegister ? 'Criar conta' : 'Entrar'}</h1>
        <p className="muted">Controle suas receitas e despesas em poucos segundos.</p>

        <label>
          E-mail
          <input
            type="email"
            autoComplete="email"
            autoFocus
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>

        <label>
          Senha
          <input
            type="password"
            autoComplete={isRegister ? 'new-password' : 'current-password'}
            required
            minLength={isRegister ? MIN_PASSWORD_LENGTH : undefined}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {isRegister && <small className="muted">Mínimo de {MIN_PASSWORD_LENGTH} caracteres.</small>}
        </label>

        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}

        <button type="submit" className="primary" disabled={busy}>
          {busy ? 'Aguarde…' : isRegister ? 'Criar conta' : 'Entrar'}
        </button>

        <p className="muted center">
          {isRegister ? (
            <>
              Já tem conta? <Link to="/login">Entrar</Link>
            </>
          ) : registrationOpen ? (
            <>
              Ainda não tem conta? <Link to="/register">Cadastre-se</Link>
            </>
          ) : null}
        </p>
      </form>
    </main>
  )
}
