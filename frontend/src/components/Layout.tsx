import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth-context'

export default function Layout() {
  const { signOut } = useAuth()

  return (
    <div className="shell">
      <header className="topbar">
        <span className="brand">Gestão Financeira</span>
        <nav aria-label="Principal">
          <NavLink to="/" end>
            Resumo
          </NavLink>
          <NavLink to="/transactions">Lançamentos</NavLink>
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
