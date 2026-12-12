import { QueryClientProvider } from '@tanstack/react-query';
import { MotionConfig } from 'framer-motion';
import { useEffect, type ReactNode } from 'react';
import { queryClient } from '../query/query-client';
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

export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <QueryClientProvider client={queryClient}>
      <MotionConfig reducedMotion="user">
        <ToastProvider>
          <ThemeBinder />
          <AuthBootstrap />
          {children}
        </ToastProvider>
      </MotionConfig>
    </QueryClientProvider>
  );
}
