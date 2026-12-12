import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { motion, useReducedMotion } from 'framer-motion';
import {
  Activity, AlertTriangle, ArrowRight, Beaker, Bell, Check, CircleAlert, Clock3, Cpu,
  Droplet, Factory, Filter, Gauge, Sparkles, Thermometer, Waves,
} from 'lucide-react';
import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { waterGuardianApi } from '../api/water-guardian';
import { useActiveSite, useSiteReadings, useSiteSummary } from '../hooks/use-site-data';
import { useSiteRealtime } from '../hooks/use-site-realtime';
import { useAuthStore } from '../state/auth-store';
import type { AlertRecord, FilterAssembly, PurificationCycle, SensorCode, SensorValue } from '../types';
import { Button, EmptyState, Panel, Skeleton } from '../components/ui/primitives';

const metrics: Array<{ code: SensorCode; label: string; unit: string; icon: typeof Droplet; tone: string }> = [
  { code: 'ph', label: 'pH', unit: 'pH', icon: Droplet, tone: 'mint' },
  { code: 'tds', label: 'Total dissolved solids', unit: 'mg/L', icon: Beaker, tone: 'blue' },
  { code: 'turbidity', label: 'Turbidity', unit: 'NTU', icon: Waves, tone: 'aqua' },
  { code: 'temperature', label: 'Temperature', unit: 'degC', icon: Thermometer, tone: 'gold' },
  { code: 'water_level', label: 'Water level', unit: 'm', icon: Gauge, tone: 'navy' },
];

function numeric(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === '') return null;
  const converted = Number(value);
  return Number.isFinite(converted) ? converted : null;
}

function formatValue(value: string | number | null | undefined, digits = 2): string {
  const converted = numeric(value);
  return converted === null ? '—' : new Intl.NumberFormat(undefined, { maximumFractionDigits: digits }).format(converted);
}

function formatTimestamp(value: string | null | undefined): string {
  if (!value) return 'No observation recorded';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Timestamp unavailable' : new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(date);
}

function provenance(source: string): string {
  if (source === 'hardware') return 'Hardware';
  if (source === 'simulated') return 'Simulated';
  if (source === 'imported') return 'Imported';
  return 'Manual';
}

function ReadingMetric({ code, label, unit, icon: Icon, tone, value, reducedMotion }: {
  code: SensorCode; label: string; unit: string; icon: typeof Droplet; tone: string; value?: SensorValue; reducedMotion: boolean;
}) {
  const hasValue = value?.quality_status === 'valid' && numeric(value.value) !== null;
  const displayValue = hasValue ? formatValue(value?.value, code === 'ph' ? 2 : 1) : '—';
  return (
    <motion.article className={`reading-metric reading-metric--${tone}`} initial={reducedMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.28 }}>
      <span className="reading-metric__icon"><Icon size={22} strokeWidth={1.7} aria-hidden="true" /></span>
      <div className="reading-metric__copy">
        <span className="reading-metric__label">{label}</span>
        <div className="reading-metric__value">
          {reducedMotion ? <strong>{displayValue}</strong> : <motion.strong key={displayValue} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }}>{displayValue}</motion.strong>}
          <span>{unit}</span>
        </div>
        <div className="reading-metric__meta">
          <span className={`quality-tag${hasValue ? ' quality-tag--observed' : ''}`}>{hasValue ? 'Observed' : value?.quality_status === 'missing' ? 'Missing' : 'Awaiting data'}</span>
          {value && <span className="source-tag">{provenance(value.source_kind)}</span>}
        </div>
      </div>
    </motion.article>
  );
}

function EmptyDashboard({ industrial, requests }: { industrial: boolean; requests?: { status: string; site_name: string; requested_at: string }[] }) {
  const request = requests?.[0];
  return (
    <Panel className="dashboard-empty">
      {request?.status === 'pending' ? (
        <EmptyState icon={Factory} title="Industrial site request in review" description={`${request.site_name} was submitted on ${formatTimestamp(request.requested_at)}. The site and membership will appear here after an administrator approves it.`} action={<Link className="text-link" to="/settings">Open settings <ArrowRight size={15} aria-hidden="true" /></Link>} />
      ) : (
        <EmptyState icon={industrial ? Factory : Droplet} title="No site access yet" description={industrial ? 'Submit an industrial provisioning request from onboarding or ask a system administrator to assign your site membership.' : 'Create a domestic site through onboarding, or ask an administrator to provision an organization site.'} action={<Link className="text-link" to="/welcome">Review site setup <ArrowRight size={15} aria-hidden="true" /></Link>} />
      )}
      <p className="provenance-note"><Activity size={16} aria-hidden="true" />Only site records returned by the authorized API are shown. No sample readings or predictions are inserted.</p>
    </Panel>
  );
}

function ChartTooltip({ active, payload, label, unit }: { active?: boolean; payload?: { value?: number; payload?: { source?: string } }[]; label?: string; unit: string }) {
  if (!active || !payload?.length) return null;
  return <div className="chart-tooltip"><strong>{formatTimestamp(label)}</strong><span>{formatValue(payload[0]?.value, 2)} {unit}</span><small>{provenance(payload[0]?.payload?.source || 'hardware')} observation</small></div>;
}

export function OverviewPage() {
  const { site, siteId, sitesLoading, sitesError } = useActiveSite();
  const user = useAuthStore((state) => state.user);
  const onboarding = useAuthStore((state) => state.onboarding);
  const reducedMotion = useReducedMotion();
  const [chartCode, setChartCode] = useState<SensorCode>('ph');
  const startEnd = useMemo(() => {
    const end = new Date();
    const start = new Date(end.getTime() - 7 * 24 * 60 * 60 * 1000);
    return { start: start.toISOString(), end: end.toISOString() };
  }, []);
  const summary = useSiteSummary(siteId, 60_000);
  const readings = useSiteReadings(siteId, startEnd.start, startEnd.end);
  const realtime = useSiteRealtime(siteId);
  const predictions = useQuery({ queryKey: ['predictions', siteId], queryFn: () => waterGuardianApi.predictions(siteId || ''), enabled: Boolean(siteId) });
  const cycles = useQuery({ queryKey: ['cycles', siteId], queryFn: () => waterGuardianApi.cycles(siteId || ''), enabled: Boolean(siteId) });
  const filters = useQuery({ queryKey: ['filters', siteId], queryFn: () => waterGuardianApi.filters(siteId || ''), enabled: Boolean(siteId) });
  const alerts = useQuery({ queryKey: ['alerts', siteId], queryFn: () => waterGuardianApi.alerts(siteId || 'open'), enabled: Boolean(siteId) });
  const requests = useQuery({ queryKey: ['my-provisioning-requests'], queryFn: waterGuardianApi.myProvisioningRequests, enabled: !siteId && Boolean(user) });
  const chartMetric = metrics.find((metric) => metric.code === chartCode) || metrics[0];
  const chartData = useMemo(() => {
    const points = readings.data?.items.flatMap((batch) => batch.readings
      .filter((reading) => reading.sensor_code === chartCode && reading.quality_status === 'valid' && numeric(reading.normalized_value) !== null)
      .map((reading) => ({ at: reading.observed_at, value: numeric(reading.normalized_value) as number, source: batch.source_kind }))) || [];
    return points.sort((a, b) => new Date(a.at).getTime() - new Date(b.at).getTime());
  }, [readings.data?.items, chartCode]);
  const latest = summary.data?.readings || [];
  const activeAlerts = (alerts.data || []).filter((alert) => alert.status !== 'resolved').slice(0, 3);
  const latestCycle = cycles.data?.[0] as PurificationCycle | undefined;
  const activeFilters = filters.data as FilterAssembly[] | undefined;

  if (sitesLoading) return <div className="dashboard-page"><Skeleton className="skeleton--wide" /><Skeleton className="skeleton--row" /><Skeleton className="skeleton--wide" /></div>;
  if (sitesError) return <div className="dashboard-page"><Panel><EmptyState icon={CircleAlert} title="Site access could not be loaded" description="No monitoring data is displayed while site authorization is unavailable." action={<Button variant="secondary" onClick={() => window.location.reload()}>Retry</Button>} /></Panel></div>;
  if (!site) return <div className="dashboard-page"><EmptyDashboard industrial={onboarding?.usage_type === 'industrial'} requests={requests.data} /></div>;

  const valueFor = (code: SensorCode) => latest.find((value) => value.sensor_code === code);
  const freshness = summary.data?.latest_observed_at ? formatTimestamp(summary.data.latest_observed_at) : 'No samples yet';
  const isIndustrial = site.site_type === 'industrial';

  return (
    <div className={`dashboard-page${isIndustrial ? ' dashboard-page--industrial' : ' dashboard-page--domestic'}`}>
      <section className="overview-hero" aria-labelledby="overview-title">
        <div className="overview-hero__copy">
          <div className="eyebrow-line"><span>{isIndustrial ? 'INDUSTRIAL WATER OPERATIONS' : 'DOMESTIC WATER MONITORING'}</span><i /></div>
          <h1 id="overview-title">AI Smart<br /><em>Water Guardian</em></h1>
          <p className="overview-hero__site"><Factory size={16} aria-hidden="true" />{site.name}<span aria-hidden="true">·</span>{site.timezone_name}</p>
          <div className="overview-hero__promise"><span>Monitor</span><b>·</b><span>Predict</span><b>·</b><span>Purify</span><b>·</b><span>Maintain</span></div>
        </div>
        <div className="overview-hero__art" aria-hidden="true"><span className="overview-hero__art-label">Water monitoring<br />with evidence</span></div>
        <div className="overview-hero__status">
          <span className={`realtime-dot realtime-dot--${realtime}`} />
          <span>{realtime === 'live' ? 'Updates connected' : realtime === 'connecting' ? 'Connecting to updates' : realtime === 'reconnecting' ? 'Reconnecting' : 'Updates offline'}</span>
        </div>
      </section>

      <section className="reading-strip" aria-label="Latest sensor readings">
        {metrics.map((metric) => <ReadingMetric key={metric.code} {...metric} value={valueFor(metric.code)} reducedMotion={Boolean(reducedMotion)} />)}
      </section>

      <section className="dashboard-main-grid" aria-label="Site overview">
        <Panel className="trend-panel">
          <div className="panel-heading panel-heading--chart">
            <div className="panel-heading__title"><span className="panel-heading__icon"><Activity size={19} aria-hidden="true" /></span><div><h2>{isIndustrial ? 'Industrial sensor analytics' : 'Water quality trend'}</h2><p>{isIndustrial ? 'Valid observations across this site · last 7 days' : 'Valid observations from this site · last 7 days'}</p></div></div>
            <label className="chart-filter"><span className="sr-only">Chart measurement</span><select value={chartCode} onChange={(event) => setChartCode(event.target.value as SensorCode)}>{metrics.map((metric) => <option key={metric.code} value={metric.code}>{metric.label}</option>)}</select></label>
          </div>
          {readings.isLoading ? <Skeleton className="chart-skeleton" /> : readings.isError ? <EmptyState icon={CircleAlert} title="History could not be loaded" description="The chart is hidden until the authorized readings endpoint responds." /> : chartData.length === 0 ? (
            <div className="chart-empty"><EmptyState icon={Waves} title="No trend yet" description={`No valid ${chartMetric.label.toLowerCase()} observations were returned for this period. The chart will populate from actual site readings.`} /></div>
          ) : (
            <div className="chart-canvas" role="img" aria-label={`${chartMetric.label} historical observations chart`}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 12, right: 10, left: -16, bottom: 0 }}>
                  <defs><linearGradient id="readingFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#12a58e" stopOpacity={0.27} /><stop offset="100%" stopColor="#12a58e" stopOpacity={0.015} /></linearGradient></defs>
                  <CartesianGrid stroke="var(--line)" strokeDasharray="4 5" vertical={false} />
                  <XAxis dataKey="at" tickFormatter={(value) => new Intl.DateTimeFormat(undefined, { weekday: 'short', hour: 'numeric' }).format(new Date(value))} tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} minTickGap={24} />
                  <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} axisLine={false} tickLine={false} width={48} />
                  <Tooltip content={<ChartTooltip unit={chartMetric.unit} />} />
                  <Area type="monotone" dataKey="value" stroke="#078d80" strokeWidth={2.5} fill="url(#readingFill)" activeDot={{ r: 5, fill: '#078d80', stroke: 'var(--surface)' }} isAnimationActive={!reducedMotion} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
          <div className="chart-footer"><span>Source provenance is retained with each observation.</span><Link to="/monitoring" className="text-link">Open live monitoring <ArrowRight size={14} aria-hidden="true" /></Link></div>
        </Panel>

        <Panel className="snapshot-panel">
          <div className="panel-heading"><div><h2>{isIndustrial ? 'Operations snapshot' : 'Monitoring snapshot'}</h2><p>{isIndustrial ? 'Site device and alert state' : 'Observed system state'}</p></div><span className="snapshot-panel__icon"><Clock3 size={19} aria-hidden="true" /></span></div>
          {summary.isLoading ? <Skeleton className="skeleton--row" /> : summary.isError ? <p className="inline-error">Snapshot unavailable. No status is inferred.</p> : (
            <>
              <div className="snapshot-date"><span>Last observed</span><strong>{freshness}</strong></div>
              <div className="snapshot-stats">
                <div><span>Devices online</span><strong>{summary.data?.online_device_count ?? '—'}<small> / {summary.data?.total_device_count ?? '—'}</small></strong></div>
                <div><span>Open alerts</span><strong>{summary.data?.open_alert_count ?? '—'}</strong></div>
              </div>
              <p className="safety-note"><Check size={15} aria-hidden="true" />Telemetry summary only. This is not a water safety assessment.</p>
            </>
          )}
        </Panel>
      </section>

      <section className="overview-operations" aria-label="Operational records">
        <Panel className="operation-card operation-card--prediction">
          <div className="operation-card__icon"><SparklesIcon /></div>
          <div className="operation-card__copy"><span className="eyebrow">AI PREDICTIONS</span><h2>{predictions.data?.inference.status === 'available' ? 'Model available' : 'Model unavailable'}</h2><p>{predictions.data?.inference.status === 'available' ? `Version ${predictions.data.inference.model_version || 'not provided'} · ${predictions.data.items.length} stored outputs` : predictions.data?.inference.message || 'No validated project model is currently available. No forecast or confidence is shown.'}</p></div>
          <Link className="round-link" to="/predictions" aria-label="Open AI predictions"><ArrowRight size={18} aria-hidden="true" /></Link>
        </Panel>
        <Panel className="operation-card operation-card--treatment">
          <div className="operation-card__icon"><Filter size={25} strokeWidth={1.6} aria-hidden="true" /></div>
          <div className="operation-card__copy"><span className="eyebrow">PURIFICATION HISTORY</span><h2>{latestCycle ? latestCycle.status.replace('_', ' ') : 'No cycle recorded'}</h2><p>{latestCycle ? `Most recent record · ${formatTimestamp(latestCycle.started_at)}` : 'Treatment history appears after a user records a cycle.'}</p></div>
          <Link className="round-link" to="/purification" aria-label="Open purification history"><ArrowRight size={18} aria-hidden="true" /></Link>
        </Panel>
        <Panel className="operation-card operation-card--alerts">
          <div className="operation-card__icon"><Bell size={25} strokeWidth={1.6} aria-hidden="true" /></div>
          <div className="operation-card__copy"><span className="eyebrow">ALERTS</span><h2>{summary.data?.open_alert_count ?? '—'} open</h2><p>{activeAlerts[0] ? activeAlerts[0].title : 'No open site alerts were returned.'}</p></div>
          <Link className="round-link" to="/alerts" aria-label="Open alerts"><ArrowRight size={18} aria-hidden="true" /></Link>
        </Panel>
      </section>

      <section className="dashboard-bottom-grid" aria-label={isIndustrial ? 'Industrial operations' : 'Domestic maintenance'}>
        <Panel className="maintenance-panel">
          <div className="panel-heading"><div><h2>Filter maintenance</h2><p>Installed records and latest service event</p></div><Link className="text-link" to="/purification">View history <ArrowRight size={14} aria-hidden="true" /></Link></div>
          {filters.isLoading ? <Skeleton className="skeleton--row" /> : filters.isError ? <p className="inline-error">Filter records are unavailable.</p> : activeFilters?.length ? activeFilters.slice(0, 3).map((filter) => (
            <div className="maintenance-row" key={filter.id}><span className="maintenance-row__glyph"><Filter size={17} aria-hidden="true" /></span><div><strong>{filter.filter_type}</strong><small>{filter.device_name} · installed {formatTimestamp(filter.installed_at)}</small></div><span className="maintenance-row__date">{filter.last_maintenance_at ? `${filter.last_maintenance_action} · ${formatTimestamp(filter.last_maintenance_at)}` : 'No service event'}</span></div>
          )) : <EmptyState icon={Filter} title="No filter assemblies recorded" description="Filter details appear after a device is configured and maintenance is logged." />}
        </Panel>
        <Panel className="alerts-panel">
          <div className="panel-heading"><div><h2>Recent alerts</h2><p>Site-scoped operational notifications</p></div><Link className="text-link" to="/alerts">All alerts <ArrowRight size={14} aria-hidden="true" /></Link></div>
          {alerts.isLoading ? <Skeleton className="skeleton--row" /> : alerts.isError ? <p className="inline-error">Alerts could not be loaded.</p> : activeAlerts.length ? activeAlerts.map((alert: AlertRecord) => (
            <div className="alert-preview" key={alert.id}><span className={`alert-severity alert-severity--${alert.severity}`}><AlertTriangle size={16} aria-hidden="true" /></span><div><strong>{alert.title}</strong><small>{alert.status} · {formatTimestamp(alert.created_at)}</small></div></div>
          )) : <EmptyState icon={Check} title="No open alerts" description="There are no active site alerts in the API response." />}
        </Panel>
        {isIndustrial && (
          <Panel className="industrial-insight">
            <div className="panel-heading"><div><h2>Industrial operations</h2><p>Multi-device telemetry and analytics</p></div><Factory size={20} aria-hidden="true" /></div>
            <div className="industrial-insight__stats">
              <div><span>Registered devices</span><strong>{summary.data?.total_device_count ?? '—'}</strong></div>
              <div><span>Online devices</span><strong>{summary.data?.online_device_count ?? '—'} / {summary.data?.total_device_count ?? '—'}</strong></div>
              <div><span>Prediction service</span><strong>{predictions.data?.inference.status === 'available' ? 'Available' : 'Unavailable'}</strong></div>
            </div>
            <p>Anomaly detection requires its own validated model. Model outputs are decision support and do not replace operational review.</p>
            <Link className="text-link" to="/reports">Review site analytics <ArrowRight size={14} aria-hidden="true" /></Link>
          </Panel>
        )}
      </section>

      <footer className="dashboard-data-note"><Cpu size={15} aria-hidden="true" /><span>All displayed values come from this site's API records. Missing and unavailable data remain explicit; physical controls are disabled.</span></footer>
    </div>
  );
}

function SparklesIcon() {
  return <Sparkles size={25} strokeWidth={1.6} aria-hidden="true" />;
}
