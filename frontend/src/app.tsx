import { AnimatePresence, motion } from 'framer-motion';
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';
import { AppProviders } from './components/app-providers';
import { AppShell } from './components/app-shell';
import { PageTransition } from './components/ui/primitives';
import { useAuthStore, hasCompletedOnboarding } from './state/auth-store';
import { AuthLoadingPage, LoginPage, RegistrationPage } from './pages/auth-pages';
import { OnboardingPage } from './pages/onboarding-page';
import { OverviewPage } from './pages/overview-page';
import { SectionPage } from './pages/section-page';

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
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        className="route-stage"
        key={location.pathname}
        initial={{ opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -3 }}
        transition={{ duration: 0.18 }}
      >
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
                <Route path="/overview" element={<PageTransition><OverviewPage /></PageTransition>} />
                <Route path="/monitoring" element={<PageTransition><SectionPage path="/monitoring" /></PageTransition>} />
                <Route path="/predictions" element={<PageTransition><SectionPage path="/predictions" /></PageTransition>} />
                <Route path="/purification" element={<PageTransition><SectionPage path="/purification" /></PageTransition>} />
                <Route path="/reports" element={<PageTransition><SectionPage path="/reports" /></PageTransition>} />
                <Route path="/alerts" element={<PageTransition><SectionPage path="/alerts" /></PageTransition>} />
                <Route path="/devices" element={<PageTransition><SectionPage path="/devices" /></PageTransition>} />
                <Route path="/settings" element={<PageTransition><SectionPage path="/settings" /></PageTransition>} />
              </Route>
            </Route>
          </Route>
          <Route path="*" element={<main className="not-found"><h1>Page not found</h1><a className="text-link" href="/">Return to your workspace</a></main>} />
        </Routes>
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
