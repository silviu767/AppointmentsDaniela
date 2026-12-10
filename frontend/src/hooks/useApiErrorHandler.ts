import { useCallback } from 'react'
import { getApiErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function useApiErrorHandler() {
  const { handleAuthError } = useAuth()

  return useCallback(
    (error: unknown, fallback: string): string => {
      const sessionExpired = handleAuthError(error)
      if (sessionExpired) {
        return 'Sesiunea a expirat. Autentifică-te din nou.'
      }
      return getApiErrorMessage(error, fallback)
    },
    [handleAuthError],
  )
}
