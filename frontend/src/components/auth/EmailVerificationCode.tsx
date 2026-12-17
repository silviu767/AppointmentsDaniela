import { useEffect, useRef, useState, type FormEvent, type ClipboardEvent, type KeyboardEvent } from "react";
import { ApiError, getApiErrorMessage } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useLanguage } from "../../context/LanguageContext";
import type { User } from "../../types";

const RESEND_COOLDOWN_SECONDS = 60
const CODE_LENGTH = 6

const createEmptyDigits = () => {
    return Array.from({length: CODE_LENGTH}, () => '')
}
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
    
    const [digits, setDigits] = useState<string[]>(createEmptyDigits)

    const code = digits.join('')
    const isCodeComplete = digits.every((digit) => digit !== '')
    const[loading, setLoading] = useState(false)
    const [resending, setResending] = useState(false)
    const[cooldown, setCooldown] = useState(0)
    const[error, setError] = useState<string| null>(null)
    const [notice, setNotice] = useState<string | null>(null)

    const inputRefs = useRef<Array<HTMLInputElement | null>>([])
    const destinationEmail = email ?? user?.email

    useEffect(() => {
        if(cooldown <= 0) return 

        const timer = window.setTimeout(() => {
            setCooldown((value) => value - 1)
        }, 1000)
        return () => window.clearTimeout(timer)
    }, [cooldown])
    
    const focusInput = (index: number) => {
        const input = inputRefs.current[index]

        if (!input) return 

        input.focus()
        input.select()
    }

    const applyDigits = (startIndex: number, rawValue: string) => {
        const incomingDigits = rawValue
        .replace(/\D/g, '')
        .slice(0, CODE_LENGTH - startIndex)

    if(!incomingDigits) return 

    setDigits((currentDigits) => {
        const nextDigits = [...currentDigits]

        incomingDigits.split('').forEach((digit, offset) => {
            nextDigits[startIndex + offset] = digit
        })

        return nextDigits
    })
    setError(null)

    const nextIndex = Math.min(
        startIndex + incomingDigits.length,
        CODE_LENGTH - 1
    )

    focusInput(nextIndex)

    }

    const handleDigitChange = (index: number, value: string ) => {
        const incomingDigits = value.replace(/\D/g, '')

        if(!incomingDigits) {
            setDigits((currentDigits) =>
            currentDigits.map((digit, digitIndex) =>
            digitIndex === index ? '' : digit
        )
    )
    setError(null)
    return 
        
  }

  applyDigits(index, incomingDigits)


    
}

const handleKeyDown =(index: number,  event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Backspace' && !digits[index] && index > 0) {
        event.preventDefault()
        focusInput(index - 1)
        return 
    }

    if (event.key === 'ArrowLeft' && index > 0) {
        event.preventDefault()
        focusInput(index - 1)
    }

    if (event.key === 'ArrowRight' && index < CODE_LENGTH - 1) {
        event.preventDefault()
        focusInput(index + 1)
    }
}

const handlePaste = (index: number, event: ClipboardEvent<HTMLInputElement>) => {
    const pastedValue = event.clipboardData.getData('text')

    if(!pastedValue) return 

    event.preventDefault()
    applyDigits(index, pastedValue)
}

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
        setDigits(createEmptyDigits())
        setCooldown(RESEND_COOLDOWN_SECONDS)
        setNotice(texts.resendSuccess)
        inputRefs.current[0]?.focus()
    }catch (err: unknown) {
        showError(err)
    }finally {
        setResending(false)
    }
}

return (
        <div className="verification-code-panel">
        <h2>{texts.enterCodeTitle}</h2>

       <div className="verification-code-destination">
    <span className="verification-code-subtitle">
        {texts.sentToLabel}
    </span>

    {destinationEmail && (
        <p className="verification-code-email">
            {destinationEmail}
        </p>
    )}
</div>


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
                <div
                    className="verification-code-inputs"
                    role="group"
                    aria-label={texts.enterCodeTitle}
                >

                    {digits.map((digit, index) =>(
                        <input 
                        key={index}
                        ref={(element) => {
                            inputRefs.current[index] = element
                        }}
                        className="verification-code-input"
                        type="text"
                        inputMode="numeric"
                        autoComplete={index === 0 ? 'one-time-code' : 'off' }
                        pattern="[0-9]*"
                        maxLength={1}
                        required
                        autoFocus={index === 0}
                        value={digit}
                        aria-label={`${texts.codeLabel} ${index + 1}`}
                        disabled={loading}
                        onChange={(event) => handleDigitChange(index, event.target.value)
                        }
                        onKeyDown={(event) => handleKeyDown(index, event)}
                        onPaste={(event) => handlePaste(index, event)}
                        onFocus={(event) => event.target.select()}
                        />
                     ))}
                </div>
            </div>
            <button
                type="submit"
                className="btn-confirma"
                disabled={loading || !isCodeComplete}
            >
                {loading ? texts.submitting : texts.confirm}
            </button>

        </form>

        <button
        type="button"
        className="verification-code-resend"
        onClick={handleResend}
        disabled={resending || cooldown > 0}
        >
            {resending ? texts.resending : texts.resend}
        </button>

        {cooldown > 0 && (
            <p className="verification-code-cooldown">
                {texts.resendIn.replace('{seconds}', String(cooldown)) }
            </p>
        )}
    </div>
)
}