import { useEffect } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth-context'
import { api } from '../lib/api'
import { currentMonth } from '../lib/dates'
import { useRefreshFinance } from '../lib/queries'

export default function Layout() {
  const { signOut } = useAuth()
  const refreshFinance = useRefreshFinance()

  // Lança as recorrentes do mês atual que já venceram, ao abrir o app. A geração
  // é idempotente no backend, então abrir várias vezes (ou o StrictMode chamar
  // duas) não duplica. Sempre atualiza a tela quando algo foi criado: marcar a
  // primeira chamada como "cancelada" escondia o lançamento até recarregar.
  useEffect(() => {
    const { year, month } = currentMonth()
    api
      .generateRecurring(year, month)
      .then((result) => {
        if (result.created > 0) void refreshFinance()
      })
      .catch(() => {
        // falha silenciosa: o usuário pode lançar pela tela de Recorrentes
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps -- só ao montar o layout (após o login)
  }, [])

  return (
    <div className="shell">
      <header className="topbar">
        <span className="brand">Gestão Financeira</span>
        <nav aria-label="Principal">
          <NavLink to="/" end>
            Resumo
          </NavLink>
          <NavLink to="/transactions">Lançamentos</NavLink>
          <NavLink to="/recurring">Recorrentes</NavLink>
          <NavLink to="/debts">Dívidas</NavLink>
          <NavLink to="/settings">Cadastros</NavLink>
        </nav>
        <button type="button" className="link-button" onClick={signOut}>
          Sair
        </button>
      </header>
      <main className="content">
        <Outlet />
      </main>
    </div>
  )
}
