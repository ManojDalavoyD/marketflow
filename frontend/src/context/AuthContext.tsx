import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { apiRequest, getStoredToken, setStoredToken } from '../api/client'

export type RoleName = 'Admin' | 'Data Operations' | 'Analyst' | 'Read-only'

export interface UserProfile {
  id: number
  email: string
  full_name: string
  role: RoleName
  partner_ids: number[]
  is_active: boolean
}

interface AuthContextValue {
  user: UserProfile | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = getStoredToken()
    if (!token) {
      setLoading(false)
      return
    }
    apiRequest<UserProfile>('/api/v1/auth/me')
      .then(setUser)
      .catch(() => {
        setStoredToken(null)
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  async function login(email: string, password: string) {
    const data = await apiRequest<{ access_token: string }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    setStoredToken(data.access_token)
    const me = await apiRequest<UserProfile>('/api/v1/auth/me')
    setUser(me)
  }

  function logout() {
    setStoredToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
