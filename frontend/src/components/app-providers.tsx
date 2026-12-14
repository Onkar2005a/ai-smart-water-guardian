import { QueryClientProvider } from '@tanstack/react-query';
import { MotionConfig } from 'framer-motion';
import { useEffect, useState, type ReactNode } from 'react';
import { createQueryClient } from '../query/query-client';
import { useAuthStore } from '../state/auth-store';
import { useUiStore } from '../state/ui-store';
import { ToastProvider } from './toast-provider';

function ThemeBinder() {
  const theme = useUiStore((state) => state.theme);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'light' ? '#07373d' : '#071b1f');
  }, [theme]);
  return null;
}

function AuthBootstrap() {
  const initialize = useAuthStore((state) => state.initialize);
  useEffect(() => { void initialize(); }, [initialize]);
  return null;
}

// Remount observers, cached results and transient UI together on an identity change.
function SessionScope({ children }: { children: ReactNode }) {
  const [client] = useState(createQueryClient);
  useEffect(() => () => client.clear(), [client]);
  return <QueryClientProvider client={client}><ToastProvider>{children}</ToastProvider></QueryClientProvider>;
}

export function AppProviders({ children }: { children: ReactNode }) {
  const userId = useAuthStore(state => state.user?.id);
  return (
    <MotionConfig reducedMotion="user">
      <ThemeBinder />
      <AuthBootstrap />
      <SessionScope key={userId ?? 'guest'}>{children}</SessionScope>
    </MotionConfig>
  );
}
