import { useEffect, useId, useState, type FormEvent } from "react";
import { ApiError, getApiErrorMessage } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useLanguage } from "../../context/LanguageContext";
import type { User } from "../../types";

const RESEND_COOLDOWN_SECONDS = 60

interface EmailVerificationCodeProps {
    email?:string | null
    onVerified: (user : User) => void | Promise<void>
}

export function EmailVerificationCode ({
    email, 
    onVerified,
}: EmailVerificationCodeProps) {
    const {user, confirmEmail, resendEmailCode} = useAuth()
    const {t} = useLanguage()
    const texts = t.auth.emailCode
    
    const [code, setCode] = useState('')
    const[loading, setLoading] = useState(false)
    const [resending, setResending] = useState(false)
    const[cooldown, setCooldown] = useState(0)
    const[error, setError] = useState<string| null>(null)
    const [notice, setNotice] = useState<string | null>(null)

    const inputId = useId()
    const destinationEmail = email ?? user?.email

    useEffect(() => {
        if(cooldown <= 0) return 

        const timer = window.setTimeout(() => {
            setCooldown((value) => value - 1)
        }, 1000)
        return () => window.clearTimeout(timer)
    }, [cooldown])
    
    const showError = (err: unknown) => {
        if(err instanceof ApiError) {
            if(err.status === 429) {
                setError(texts.tooManyAttempts)
                return 

            }
            if(err.status === 400){
                setError(getApiErrorMessage(err, texts.invalidCode))
                return 
            }
            setError(getApiErrorMessage(err, texts.genericError))
            return 
        }

        setError(err instanceof Error ? err.message : texts.genericError)
    }

    const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault()
        setError(null)
        setNotice(null)
        if (!/^\d{6}$/.test(code)) {
            setError(texts.invalidCode)
            return 
        } 

    setLoading(true)
    try {
        const verifiedUser = await confirmEmail(code)
        setNotice(texts.success)
        await onVerified(verifiedUser)
    } catch (err: unknown) {
        showError(err)
    } finally {
        setLoading(false)
    }
}

const handleResend = async () => {
    if(cooldown > 0 || resending) return 

    setError(null)
    setNotice(null)
    setResending(true)

    try {
        await resendEmailCode()
        setCode('')
        setCooldown(RESEND_COOLDOWN_SECONDS)
        setNotice(texts.resendSuccess)
    }catch (err: unknown) {
        showError(err)
    }finally {
        setResending(false)
    }
}

return (
    <div>
        <h2>{texts.title}</h2>
        <p>{texts.subtitle}</p>
        {destinationEmail && (
            <p style={{ fontWeight: 600, overflowWrap: 'anywhere' }}>
                {destinationEmail}
            </p>
        )}
        <p>{texts.sentTo}</p>

        {error && (
            <div 
            role="alert"
            style={{
                background: 'var(--red-pale)',
                border: '1px solid var(--red-border)',
                color: 'var(--red)',
                padding: '12px 16px',
                borderRadius: '12px',
                fontSize: '13.5px',
                marginBottom: '16px',

            }}
            >
                {error}
                </div>
        )}

        {notice && (
            <p role="status" style={{color: 'var(--green)', marginBottom: '16px' }}>
                {notice}
            </p>

        )}
        <form onSubmit={handleSubmit}>
            <div className="form-camp">
                <label htmlFor={inputId}>{texts.codeLabel}</label>
                <input
                id={inputId}
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]*"
                maxLength={6}
                required
                autoFocus
                value={code}
                placeholder={texts.codePlaceholder}
                disabled={loading}
                onChange={(event) => {
                    const digits = event.target.value
                    .replace(/\D/g, '')
                    .slice(0, 6)
                    setCode(digits)
                    setError(null)
                }}
                style={{
                    letterSpacing: '0.35em',
                    fontVariantNumeric: 'tabular-nums',
                }}
                />
            </div>
            <button
            type="submit"
            className="btn-confirma"
            disabled={loading || code.length !== 6}
            >
                {loading ? texts.submitting : texts.submit}
            </button>
        </form>

        <button
        type="button"
        onClick={handleResend}
        disabled={resending || cooldown > 0}
        style={{
            marginTop: '14px',
            background: 'transparent',
            border: 'none',
            color: 'var(--roz)',
            cursor: resending || cooldown > 0 ? 'not-allowed' : 'pointer',
            padding: 0,
        }}
        >
            {resending ? texts.resending : texts.resend}
        </button>

        {cooldown > 0 && (
            <p style={{ fontSize: '13px', marginTop: '8px' }}>
                {texts.resendIn.replace('{seconds}', String(cooldown)) }
            </p>
        )}
    </div>
)
}