import { createContext, useCallback, useContext, useState, type ReactNode } from 'react'

type Toast = { text: string; tone: 'ok' | 'err' }
const Ctx = createContext<(text: string, tone?: Toast['tone']) => void>(() => {})

/** Message de confirmation en bas de l'écran, lu aussi par les lecteurs d'écran. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<Toast | null>(null)
  const show = useCallback((text: string, tone: Toast['tone'] = 'ok') => {
    setToast({ text, tone })
    window.setTimeout(() => setToast((t) => (t?.text === text ? null : t)), 5000)
  }, [])
  return (
    <Ctx.Provider value={show}>
      {children}
      <div role="status" aria-live="polite" style={{ position: 'fixed', left: '50%', bottom: 24, transform: 'translateX(-50%)', zIndex: 50, maxWidth: 'calc(100% - 32px)' }}>
        {toast && (
          <div style={{ background: '#16191D', border: `1px solid ${toast.tone === 'ok' ? 'var(--green)' : 'var(--red)'}`, color: 'var(--txt)', padding: '12px 18px', borderRadius: 8, fontSize: 14, display: 'flex', gap: 10, alignItems: 'center', boxShadow: '0 10px 30px rgba(0,0,0,.5)' }}>
            <span className="sq" style={{ background: toast.tone === 'ok' ? 'var(--green)' : 'var(--red)' }} />{toast.text}
          </div>
        )}
      </div>
    </Ctx.Provider>
  )
}
export const useToast = () => useContext(Ctx)
