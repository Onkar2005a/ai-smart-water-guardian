import { useQuery } from '@tanstack/react-query';
import { ArrowRight, Building2, CircleAlert, Clock3, Cpu, Droplets, RefreshCw, Waves } from 'lucide-react';
import { Link } from 'react-router-dom';
import { apiRequest } from '../api/client';
import { EmptyState, Panel, Skeleton, Button } from '../components/ui/primitives';
import { useAuthStore } from '../state/auth-store';
import type { Site } from '../types';

export function OverviewPage() {
  const onboarding = useAuthStore((state) => state.onboarding);
  const sites = useQuery({ queryKey: ['sites'], queryFn: () => apiRequest<Site[]>('/sites') });
  const industrial = onboarding?.usage_type === 'industrial';
  const Icon = industrial ? Building2 : Droplets;

  return (
    <div className="overview-page">
      <section className="overview-hero" aria-labelledby="overview-title">
        <div className="overview-hero__copy">
          <h1 id="overview-title">AI Smart<br /><em>Water Guardian</em></h1>
          <p>{industrial ? 'Industrial water monitoring and treatment records.' : 'Domestic water quality and purification records.'}</p>
          <div className="overview-hero__promise"><span>Monitor</span><i aria-hidden="true" /><span>Understand</span><i aria-hidden="true" /><span>Maintain</span></div>
        </div>
        <div className="overview-hero__art" role="img" aria-label="Water ripple with a suspended droplet" />
        <div className="overview-hero__identity"><span><Icon size={16} aria-hidden="true" />{industrial ? 'Industrial workspace' : 'Domestic workspace'}</span></div>
      </section>

      <div className="overview-heading-row">
        <div><h2>Your workspace</h2><p>Live observations appear after an authorized site and device are connected.</p></div>
        {sites.isSuccess && <span className="subtle-count">{sites.data.length} {sites.data.length === 1 ? 'site' : 'sites'} assigned</span>}
      </div>

      {sites.isLoading && (
        <div className="loading-stack" aria-label="Loading site access">
          <Skeleton className="skeleton--wide" /><Skeleton className="skeleton--row" />
        </div>
      )}
      {sites.isError && (
        <Panel className="inline-error">
          <div className="inline-error__icon"><CircleAlert size={20} aria-hidden="true" /></div>
          <div><h2>Site access could not be loaded</h2><p>Check your connection and try again. No readings are shown while this request is unavailable.</p></div>
          <Button variant="secondary" size="small" onClick={() => void sites.refetch()}><RefreshCw size={15} aria-hidden="true" />Try again</Button>
        </Panel>
      )}
      {sites.isSuccess && sites.data.length === 0 && (
        <Panel className="overview-empty">
          <EmptyState
            icon={MapPinIcon}
            title="Site access is not set up yet"
            description="Your onboarding draft is saved to your account. A site administrator must provision a site and assign your role before readings or devices can appear here."
            action={<Link className="text-link" to="/welcome">Review setup choices <ArrowRight size={15} aria-hidden="true" /></Link>}
          />
          {onboarding?.connection_mode === 'simulation' && <p className="provenance-note"><Waves size={15} aria-hidden="true" />Simulation mode selected. No sample sensor readings have been generated.</p>}
          {onboarding?.connection_mode === 'hardware' && <p className="provenance-note"><Cpu size={15} aria-hidden="true" />ESP32 enrollment becomes available after a site and device are provisioned.</p>}
        </Panel>
      )}
      {sites.isSuccess && sites.data.length > 0 && (
        <>
          <Panel className="assigned-sites">
            <div className="panel-heading"><div><h2>Assigned sites</h2><p>Access provided by your organization.</p></div><span className="panel-heading__icon"><Icon size={18} aria-hidden="true" /></span></div>
            <ul className="site-list">
              {sites.data.map((site) => <li key={site.id} className="site-list__item"><span className="site-list__icon"><Icon size={18} aria-hidden="true" /></span><span className="site-list__copy"><strong>{site.name}</strong><small>{site.site_type === 'industrial' ? 'Industrial' : 'Domestic'} · {site.timezone_name}</small></span><span className="site-list__state"><span className={`status-dot${site.is_active ? '' : ' status-dot--inactive'}`} />{site.is_active ? 'Access active' : 'Site inactive'}</span></li>)}
            </ul>
          </Panel>
          <Panel className="readings-empty">
            <EmptyState icon={Clock3} title="No readings to display" description="This workspace shows only measurements recorded by an authorized device or operator. No sensor history has been returned yet." action={<Link className="text-link" to="/devices">View device setup <ArrowRight size={15} aria-hidden="true" /></Link>} />
          </Panel>
        </>
      )}
    </div>
  );
}

const MapPinIcon = Building2;
