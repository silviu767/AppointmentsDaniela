const INTERNAL_BASE_URL = 'http://daniela.local'


export function getSafeInternalRedirect(
    value: string | null | undefined,
    fallback = '/contul-meu',
): string {
    const candidate = value?.trim()

    if(!candidate || !candidate.startsWith('/') || candidate.startsWith('//')){
        return fallback
    }

    try{
        const url = new URL(candidate, INTERNAL_BASE_URL)

        if (url.origin !== INTERNAL_BASE_URL) {
            return fallback
        }
        return `${url.pathname}${url.search}${url.hash}`
    } catch {
        return fallback 
    }
    }
