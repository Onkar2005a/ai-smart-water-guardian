import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Check, Info, X, XCircle } from 'lucide-react';
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import type { ToastMessage } from '../types';

type ToastInput = Omit<ToastMessage, 'id'>;
type ToastContextValue = { pushToast: (toast: ToastInput) => void };
const ToastContext = createContext<ToastContextValue | null>(null);

export function useToast(): ToastContextValue {
  const value = useContext(ToastContext);
  if (!value) throw new Error('useToast must be used within ToastProvider');
  return value;
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [messages, setMessages] = useState<ToastMessage[]>([]);
  const reduceMotion = useReducedMotion();

  const dismiss = useCallback((id: string) => {
    setMessages((items) => items.filter((item) => item.id !== id));
  }, []);

  const pushToast = useCallback((toast: ToastInput) => {
    const id = crypto.randomUUID();
    setMessages((items) => [...items, { ...toast, id }].slice(-4));
    window.setTimeout(() => dismiss(id), 4800);
  }, [dismiss]);

  const contextValue = useMemo(() => ({ pushToast }), [pushToast]);
  return (
    <ToastContext.Provider value={contextValue}>
      {children}
      <div className="toast-viewport" aria-live="polite" aria-label="Notifications">
        <AnimatePresence initial={false}>
          {messages.map((toast) => {
            const Icon = toast.kind === 'success' ? Check : toast.kind === 'error' ? XCircle : Info;
            return (
              <motion.div
                key={toast.id}
                className={`toast toast--${toast.kind}`}
                initial={reduceMotion ? false : { opacity: 0, y: 12, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={reduceMotion ? undefined : { opacity: 0, x: 12 }}
                transition={{ duration: 0.18 }}
                role={toast.kind === 'error' ? 'alert' : 'status'}
              >
                <Icon size={18} aria-hidden="true" />
                <div className="toast__copy"><strong>{toast.title}</strong>{toast.description && <p>{toast.description}</p>}</div>
                <button type="button" className="toast__close" aria-label="Dismiss notification" onClick={() => dismiss(toast.id)}><X size={16} /></button>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  );
}
