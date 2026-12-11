/* eslint-disable react-refresh/only-export-components */
import {    
      createContext,
      useCallback,
      useContext,
      useMemo,
      useRef,
      useState,
      type ReactNode,
    } from 'react'
    import { useNavigate } from 'react-router-dom'
    import { useAuth } from './AuthContext'
    import { getSafeInternalRedirect } from '../utils/safeRedirect'
    import { AuthRequiredModal } from '../components/auth/AuthRequiredModal'
    interface BookingAuthContextType {
          requireAuthForBooking: (destination?: string) => void
          isAuthModalOpen: boolean
          authDestination: string
          openAuthModal: (destination?: string) => void
          closeAuthModal: () => void
          completeBookingAuth: () => void
        }
        const BookingAuthContext = createContext<BookingAuthContextType | undefined>(
            undefined,
        )
        
        export function BookingAuthProvider({ children }: { children: ReactNode }) {
            const { user, loading } = useAuth()
            const navigate = useNavigate()
            
            const [isAuthModalOpen, setIsAuthModalOpen] = useState(false)
            const [authDestination, setAuthDestination] = useState('/programare')
            const authDestinationRef = useRef('/programare')

            const openAuthModal = useCallback((destination = '/programare') => {
                const target = getSafeInternalRedirect(destination, '/programare')

                authDestinationRef.current = target
                setAuthDestination(target)
                setIsAuthModalOpen(true)
            }, [])

            const closeAuthModal = useCallback(() => {
                setIsAuthModalOpen(false)
            }, [])

            const requireAuthForBooking = useCallback(
                (destination = '/programare') => {
                    const target = getSafeInternalRedirect(destination, '/programare')

                    if (loading) return 

                    if(user) {
                        navigate(target)
                        return 
                    }
                    openAuthModal(target)
                },
                [loading, navigate, openAuthModal, user],
            )
            const completeBookingAuth = useCallback(() => {
                const target = authDestinationRef.current

                setIsAuthModalOpen(false)
                navigate(target)
            }, [navigate])

            const value = useMemo(
                () => ({
                    closeAuthModal,
                    requireAuthForBooking,
                    isAuthModalOpen,
                    authDestination,
                    openAuthModal,
                    completeBookingAuth,
                }),
                [
                    authDestination,
                    closeAuthModal,
                    completeBookingAuth,
                    isAuthModalOpen,
                    openAuthModal,
                    requireAuthForBooking,
                ],
            )
            return (
                <BookingAuthContext.Provider value={value}>
                    {children}
                    <AuthRequiredModal />


                </BookingAuthContext.Provider>
            )
        }

        export function useBookingAuth() {
            const context = useContext(BookingAuthContext)

            if (!context) {
                throw new Error('useBookingAuth must be used within BookingAuthProvider')
            }

            return context
        }