import { useQuery } from '@tanstack/react-query';
import { Activity, Bell, Building2, ChartNoAxesColumnIncreasing, CircleAlert, Cpu, FlaskConical, Sparkles } from 'lucide-react';
import { Link } from 'react-router-dom';
import { apiRequest } from '../api/client';
import { EmptyState, Panel, Skeleton } from '../components/ui/primitives';
import { useAuthStore } from '../state/auth-store';
import { useUiStore } from '../state/ui-store';
import type { Site } from '../types';

const sections = {
  '/monitoring': { title: 'Live monitoring', description: 'Real-time observations from sensors assigned to your sites.', icon: Activity },
  '/predictions': { title: 'AI predictions', description: 'Versioned model results and their limitations.', icon: Sparkles },
  '/purification': { title: 'Purification', description: 'Recorded treatment and filter maintenance history.', icon: FlaskConical },
  '/reports': { title: 'Reports', description: 'Descriptive analytics for authorized site readings.', icon: ChartNoAxesColumnIncreasing },
  '/alerts': { title: 'Alerts', description: 'Site-scoped notices and acknowledgement records.', icon: Bell },
  '/devices': { title: 'Devices', description: 'Registered ESP32 devices and their configured sensors.', icon: Cpu },
  '/settings': { title: 'Settings', description: 'Personal workspace preferences and account details.', icon: Building2 },
} as const;

type InferenceStatus = { status: 'available' | 'model_unavailable'; model_name: string | null; model_version: string | null; message: string };

export function SectionPage({ path }: { path: keyof typeof sections }) {
  const section = sections[path];
  const sites = useQuery({ queryKey: ['sites'], queryFn: () => apiRequest<Site[]>('/sites') });
  const siteId = sites.data?.[0]?.id;
  const inference = useQuery({
    queryKey: ['prediction-status', siteId],
    queryFn: () => apiRequest<InferenceStatus>(`/sites/${siteId}/predictions/status`),
    enabled: path === '/predictions' && Boolean(siteId),
  });
  const user = useAuthStore((state) => state.user);
  const onboarding = useAuthStore((state) => state.onboarding);
  const theme = useUiStore((state) => state.theme);
  const toggleTheme = useUiStore((state) => state.toggleTheme);

  if (path === '/settings') {
    return (
      <div className="section-page">
        <header className="section-heading"><h1>Settings</h1><p>Personal workspace preferences and account details.</p></header>
        <Panel className="settings-panel">
          <h2>Appearance</h2><p>Choose the light or dark interface. Your preference is stored in this browser.</p>
          <div className="theme-choice" role="group" aria-label="Appearance theme">
            <button type="button" aria-pressed={theme === 'light'} className={theme === 'light' ? 'theme-choice__option theme-choice__option--selected' : 'theme-choice__option'} onClick={() => useUiStore.getState().setTheme('light')}>Light</button>
            <button type="button" aria-pressed={theme === 'dark'} className={theme === 'dark' ? 'theme-choice__option theme-choice__option--selected' : 'theme-choice__option'} onClick={toggleTheme}>Dark</button>
          </div>
        </Panel>
        <Panel className="settings-panel">
          <h2>Workspace preference</h2>
          <p>{onboarding?.usage_type === 'industrial' ? 'Industrial monitoring and treatment' : onboarding?.usage_type === 'domestic' ? 'Domestic water quality and purification' : 'Not selected'}</p>
          <p className="settings-panel__note">This preference changes presentation only. It does not grant administrative or site access.</p>
          <Link className="text-link" to="/welcome">Review setup choices</Link>
        </Panel>
        <Panel className="settings-panel settings-panel--account">
          <div className="settings-panel__head"><div><h2>Account</h2><p>Profile details provided by the authentication service.</p></div><span className="role-chip">{user?.global_roles.includes('admin') ? 'Administrator' : 'Standard account'}</span></div>
          <dl className="profile-details"><div><dt>Name</dt><dd>{user?.display_name}</dd></div><div><dt>Email</dt><dd>{user?.email}</dd></div></dl>
        </Panel>
      </div>
    );
  }

  const Icon = section.icon;
  return (
    <div className="section-page">
      <header className="section-heading"><span className="section-heading__icon"><Icon size={20} aria-hidden="true" /></span><h1>{section.title}</h1><p>{section.description}</p></header>
      {sites.isLoading && <Skeleton className="skeleton--wide" />}
      {sites.isError && <Panel><EmptyState icon={CircleAlert} title="Site access could not be loaded" description="Check your connection and try again. No site data is shown while this request is unavailable." /></Panel>}
      {sites.isSuccess && !siteId && <Panel><EmptyState icon={Building2} title="No site assigned" description="A site administrator must provision a site and assign your role before this section can show site records." /></Panel>}
      {sites.isSuccess && Boolean(siteId) && path === '/predictions' && (
        <Panel className="model-status-panel">
          {inference.isLoading ? <Skeleton className="skeleton--row" /> : inference.isError ? <EmptyState icon={CircleAlert} title="Model status could not be loaded" description="No prediction or confidence value is displayed. Try again when the API is available." /> : inference.data?.status === 'model_unavailable' ? (
            <EmptyState icon={Sparkles} title="No trained model is available" description={inference.data.message || 'Prediction output is unavailable until a validated project model is registered.'} />
          ) : inference.data?.status === 'available' ? (
            <EmptyState icon={Sparkles} title="Model is available" description={`Model status was returned by the API${inference.data.model_version ? ` · version ${inference.data.model_version}` : ''}. Historical prediction records will appear here when returned for this site.`} />
          ) : null}
        </Panel>
      )}
      {sites.isSuccess && Boolean(siteId) && path !== '/predictions' && (
        <Panel className="section-placeholder">
          <EmptyState icon={Icon} title="This view is being prepared" description="Only records returned by the authorized site API will appear here. This foundation does not generate readings or operational history." />
        </Panel>
      )}
    </div>
  );
}
