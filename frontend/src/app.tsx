import { lazy, Suspense } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';
import { AppProviders } from './components/app-providers';
import { AppShell } from './components/app-shell';
import { PageTransition, Skeleton } from './components/ui/primitives';
import { useAuthStore, hasCompletedOnboarding } from './state/auth-store';
import { AuthLoadingPage, LoginPage, RegistrationPage } from './pages/auth-pages';
import { OnboardingPage } from './pages/onboarding-page';

const TechnicalPage = lazy(() => import('./pages/technical-page'));
const OverviewPage = lazy(() => import('./pages/overview-page').then((module) => ({ default: module.OverviewPage })));
const MonitoringPage = lazy(() => import('./pages/workspace-pages').then((module) => ({ default: module.MonitoringPage })));
const PredictionsPage = lazy(() => import('./pages/workspace-pages').then((module) => ({ default: module.PredictionsPage })));
const PurificationPage = lazy(() => import('./pages/workspace-pages').then((module) => ({ default: module.PurificationPage })));
const ReportsPage = lazy(() => import('./pages/workspace-pages').then((module) => ({ default: module.ReportsPage })));
const AlertsPage = lazy(() => import('./pages/workspace-pages').then((module) => ({ default: module.AlertsPage })));
const DevicesPage = lazy(() => import('./pages/workspace-pages').then((module) => ({ default: module.DevicesPage })));
const SettingsPage = lazy(() => import('./pages/workspace-pages').then((module) => ({ default: module.SettingsPage })));

function RequireAuth() {
  const status = useAuthStore((state) => state.status);
  const user = useAuthStore((state) => state.user);
  if (status === 'loading') return <AuthLoadingPage />;
  if (!user) return <Navigate to="/login" replace />;
  return <Outlet />;
}

function GuestOnly() {
  const status = useAuthStore((state) => state.status);
  const user = useAuthStore((state) => state.user);
  const onboarding = useAuthStore((state) => state.onboarding);
  if (status === 'loading') return <AuthLoadingPage />;
  if (user) return <Navigate to={hasCompletedOnboarding(onboarding) ? '/overview' : '/welcome'} replace />;
  return <Outlet />;
}

function RequireOnboarding() {
  const onboarding = useAuthStore((state) => state.onboarding);
  if (!hasCompletedOnboarding(onboarding)) return <Navigate to="/welcome" replace />;
  return <Outlet />;
}

function IndexRedirect() {
  const status = useAuthStore((state) => state.status);
  const user = useAuthStore((state) => state.user);
  const onboarding = useAuthStore((state) => state.onboarding);
  if (status === 'loading') return <AuthLoadingPage />;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={hasCompletedOnboarding(onboarding) ? '/overview' : '/welcome'} replace />;
}

function RouteTransitions() {
  const location = useLocation();
  const reduceMotion = useReducedMotion();
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        className="route-stage"
        key={location.pathname}
        initial={reduceMotion ? false : { opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        exit={reduceMotion ? undefined : { opacity: 0, y: -3 }}
        transition={{ duration: reduceMotion ? 0.01 : 0.18 }}
      >
        <Suspense fallback={<div className="route-loading" role="status" aria-label="Loading page"><Skeleton className="skeleton--wide" /><Skeleton className="skeleton--row" /></div>}>
        <Routes location={location}>
          <Route path="/" element={<IndexRedirect />} />
          <Route element={<GuestOnly />}>
            <Route path="/login" element={<PageTransition><LoginPage /></PageTransition>} />
            <Route path="/register" element={<PageTransition><RegistrationPage /></PageTransition>} />
          </Route>
          <Route element={<RequireAuth />}>
            <Route path="/welcome" element={<PageTransition><OnboardingPage /></PageTransition>} />
            <Route element={<RequireOnboarding />}>
              <Route element={<AppShell />}>
                <Route path="/technical" element={<TechnicalPage />} />
                <Route path="/overview" element={<PageTransition><OverviewPage /></PageTransition>} />
                <Route path="/monitoring" element={<PageTransition><MonitoringPage /></PageTransition>} />
                <Route path="/predictions" element={<PageTransition><PredictionsPage /></PageTransition>} />
                <Route path="/purification" element={<PageTransition><PurificationPage /></PageTransition>} />
                <Route path="/reports" element={<PageTransition><ReportsPage /></PageTransition>} />
                <Route path="/alerts" element={<PageTransition><AlertsPage /></PageTransition>} />
                <Route path="/devices" element={<PageTransition><DevicesPage /></PageTransition>} />
                <Route path="/settings" element={<PageTransition><SettingsPage /></PageTransition>} />
              </Route>
            </Route>
          </Route>
          <Route path="*" element={<main className="not-found"><h1>Page not found</h1><a className="text-link" href="/">Return to your workspace</a></main>} />
        </Routes>
        </Suspense>
      </motion.div>
    </AnimatePresence>
  );
}

export function App() {
  return (
    <AppProviders>
      <BrowserRouter>
        <RouteTransitions />
      </BrowserRouter>
    </AppProviders>
  );
}
