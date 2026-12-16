/* eslint-disable react-refresh/only-export-components */
import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  type ReactNode,
} from 'react'
import type { User } from '../types'
import {
  ApiError,
  getApiErrorMessage,
  getCurrentUser,
  loginUser,
  registerUser,
  verifyEmailCode,
  resendVerificationEmail,
} from '../api/client'


interface AuthContextType {
  user: User | null
  token: string | null
  loading: boolean
  sessionError: string | null
  login: (email: string, password: string) => Promise<User>
  register: (data: {
    email: string
    password: string
    first_name: string
    last_name: string
    phone?: string
  }) => Promise<User>
  logout: () => void
  refreshUser: () => Promise<void>
  handleAuthError: (error: unknown) => boolean
  setSessionToken: (token: string) => void
  confirmEmail: (code:string) => Promise<User>
  resendEmailCode: () => Promise<User>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

const TOKEN_KEY = 'dn_auth_token'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY))
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState<boolean>(!!localStorage.getItem(TOKEN_KEY))
  const [sessionError, setSessionError] = useState<string | null>(null)
  const confirmEmail = async (code: string): Promise<User> => {
    const activeToken = localStorage.getItem(TOKEN_KEY)

    if (!activeToken) {
      throw Error('Sesiunea a expirat. Autentifica-te din nou. ')
    }
    const verifiedUser = await verifyEmailCode(activeToken, code)
    setUser(verifiedUser)
    setSessionError(null)
    return verifiedUser
  }

  const resendEmailCode = async (): Promise<User> => {
    const activeToken = localStorage.getItem(TOKEN_KEY)

    if(!activeToken) {
      throw Error('Sesiunea a expirat. Autentifica-te din nou.')
    }
    const updateUser = await resendVerificationEmail(activeToken)
    setUser(updateUser)
    return updateUser
  }


  
  useEffect(() => {
    let cancelled = false

    async function verifySession() {
      if (!token) {
        await Promise.resolve()
        if (!cancelled) {
          setUser(null)
          setSessionError(null)
          setLoading(false)
        }
        return
      }

      try {
        const u = await getCurrentUser(token)
        if (!cancelled) {
          setUser(u)
          setSessionError(null)
        }
      } catch (error: unknown) {
        // Doar o sesiune invalidă/expirată (401) șterge tokenul.
        // Erorile de rețea sau 500 nu trebuie să delogheze utilizatorul.
        if (error instanceof ApiError && error.status === 401) {
          if (!cancelled) {
            localStorage.removeItem(TOKEN_KEY)
            setToken(null)
            setUser(null)
            setSessionError(null)
          }
        } else if (!cancelled) {
          setSessionError(
            getApiErrorMessage(error, 'Nu am putut verifica sesiunea. Încearcă din nou.'),
          )
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    void verifySession()
    return () => {
      cancelled = true
    }
  }, [token])

  const login = async (email: string, password: string): Promise<User> => {
    const res = await loginUser(email, password)
    localStorage.setItem(TOKEN_KEY, res.access_token)
    setToken(res.access_token)
    try {
      const u = await getCurrentUser(res.access_token)
      setUser(u)
      setSessionError(null)
      return u
    } catch (error) {
      // Nu ștergem tokenul decât dacă serverul îl respinge explicit.
      if (error instanceof ApiError && error.status === 401) {
        localStorage.removeItem(TOKEN_KEY)
        setToken(null)
      }
      setUser(null)
      throw error
    }
  }

  const register = async (data: {
    email: string
    password: string
    first_name: string
    last_name: string
    phone?: string
  }): Promise<User> => {
    await registerUser(data)
    return login(data.email, data.password)
  }

  const setSessionToken = useCallback((newToken: string) => {
    localStorage.setItem(TOKEN_KEY, newToken)
    setToken(newToken)
    setSessionError(null)
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setToken(null)
    setUser(null)
    setSessionError(null)
  }, [])

  const refreshUser = useCallback(async () => {
    if (!token) return
    try {
      const u = await getCurrentUser(token)
      setUser(u)
      setSessionError(null)
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        logout()
      } else {
        setSessionError(
          getApiErrorMessage(error, 'Nu am putut verifica sesiunea. Încearcă din nou.'),
        )
      }
      throw error
    }
  }, [token, logout])

  // Returnează true dacă eroarea a însemnat o sesiune invalidă și a fost ștearsă.
  // 403 înseamnă autentificat, dar fără drepturi (de ex. email neverificat).
  const handleAuthError = useCallback(
    (error: unknown): boolean => {
      if (error instanceof ApiError && error.status === 401) {
        logout()
        return true
      }
      return false
    },
    [logout],
  )

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        sessionError,
        login,
        register,
        logout,
        refreshUser,
        handleAuthError,
        setSessionToken,
        confirmEmail,
        resendEmailCode,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
