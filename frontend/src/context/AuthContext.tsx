import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { api, clearAccessToken, setAccessToken } from '../services/api'

export interface User { id: string; name: string; email: string }
interface AuthValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (name: string, email: string, password: string) => Promise<void>
  logout: () => void
}
const AuthContext = createContext<AuthValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading] = useState(false)
  const logout = useCallback(() => { clearAccessToken(); setUser(null) }, [])
  const login = useCallback(async (email: string, password: string) => {
    const { data } = await api.post('/api/v1/auth/login', { email, password })
    setUser(data.user)
    setAccessToken(data.access_token, data.expires_in, logout)
  }, [logout])
  const register = useCallback(async (name: string, email: string, password: string) => {
    await api.post('/api/v1/auth/register', { name, email, password })
    await login(email, password)
  }, [login])
  const value = useMemo(() => ({ user, loading, login, register, logout }), [user, loading, login, register, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used within AuthProvider')
  return value
}
