import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AuthContext } from '../auth-context'
import { api } from '../lib/api'
import AuthPage from './AuthPage'

function renderPage(mode: 'login' | 'register') {
  const auth = {
    isAuthenticated: false,
    signIn: vi.fn(),
    signUp: vi.fn(),
    signOut: vi.fn(),
  }
  render(
    <MemoryRouter>
      <AuthContext.Provider value={auth}>
        <AuthPage mode={mode} />
      </AuthContext.Provider>
    </MemoryRouter>,
  )
}

describe('AuthPage com cadastro desativado', () => {
  afterEach(() => vi.restoreAllMocks())

  it('esconde o link de cadastro no login', async () => {
    vi.spyOn(api, 'authConfig').mockResolvedValue({ registration_open: false })
    renderPage('login')
    await waitFor(() => expect(screen.queryByText(/Cadastre-se/)).not.toBeInTheDocument())
  })

  it('mostra aviso em vez do formulário na rota de cadastro', async () => {
    vi.spyOn(api, 'authConfig').mockResolvedValue({ registration_open: false })
    renderPage('register')
    expect(await screen.findByText('Cadastro desativado')).toBeInTheDocument()
    expect(screen.queryByLabelText('Senha')).not.toBeInTheDocument()
  })

  it('mantém o cadastro quando está aberto', async () => {
    vi.spyOn(api, 'authConfig').mockResolvedValue({ registration_open: true })
    renderPage('login')
    expect(await screen.findByText(/Cadastre-se/)).toBeInTheDocument()
  })
})
