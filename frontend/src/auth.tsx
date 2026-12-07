import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { AuthContext } from './auth-context'
import { api, getToken, setToken, setUnauthorizedHandler } from './lib/api'

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [token, setTokenState] = useState<string | null>(getToken)

  const signOut = useCallback(() => {
    setToken(null)
    setTokenState(null)
    // Descarta os dados em cache: o próximo usuário não pode ver os do anterior.
    queryClient.clear()
  }, [queryClient])

  const signIn = useCallback(async (email: string, password: string) => {
    const accessToken = await api.login(email, password)
    setToken(accessToken)
    setTokenState(accessToken)
  }, [])

  const signUp = useCallback(
    async (email: string, password: string) => {
      await api.register(email, password)
      await signIn(email, password)
    },
    [signIn],
  )

  useEffect(() => {
    setUnauthorizedHandler(signOut)
    return () => setUnauthorizedHandler(null)
  }, [signOut])

  const value = useMemo(
    () => ({ isAuthenticated: token !== null, signIn, signUp, signOut }),
    [token, signIn, signUp, signOut],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
