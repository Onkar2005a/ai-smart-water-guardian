import {loadBadge} from '../api/badge';
import { lazy, Suspense } from 'react';
import { Link } from 'react-router-dom';
import { Advice } from './advice';
import '../styles/journeys.css';
import { useMemo, useState, type ReactNode } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  Activity, AlertTriangle, Bell, Check, ChevronDown, ClipboardList, Cpu,
  Download, Droplet, Factory, Filter, KeyRound, LineChart, Plus, Sparkles, LockKeyhole,
  RefreshCw, Settings2, ShieldCheck, Waves, X,
} from 'lucide-react';

import { apiRequest } from '../api/client';
import { waterGuardianApi } from '../api/water-guardian';
import { useSiteReadings, useActiveSite } from '../hooks/use-site-data';
import { useSiteRealtime } from '../hooks/use-site-realtime';
import { useAuthStore } from '../state/auth-store';
import { useUiStore } from '../state/ui-store';
import { useToast } from '../components/toast-provider';
import { Button, DataTable, EmptyState, Panel, Skeleton, TextField } from '../components/ui/primitives';
import type { AlertRecord, Device, Membership, SensorCode, SiteProvisioningRequest } from '../types';
import { ApiError } from '../api/client';
import { ApiErrorPanel, formatDateTime, NoSitePanel, PageHeading, SourceBadge, ValueText } from './dashboard/ui';

const sensorLabels: Record<SensorCode, { label: string; unit: string }> = {
  ph: { label: 'pH', unit: 'pH' }, tds: { label: 'Total dissolved solids', unit: 'mg/L' },
  turbidity: { label: 'Turbidity', unit: 'NTU' }, temperature: { label: 'Temperature', unit: '°C' },
  water_level: { label: 'Water level', unit: 'm' },
};
const isoNow = () => new Date().toISOString();
const dateValue = (days: number) => new Date(Date.now() - days * 86400000).toISOString();
const parseError = (error: unknown) => error instanceof ApiError ? error.message : 'The request could not be completed. Try again.';

function useSiteQuery<T>(key: string, queryFn: (siteId: string) => Promise<T>, interval?: number) {
  const { siteId } = useActiveSite();
  const query = useQuery({ queryKey: [key, siteId], queryFn: () => queryFn(siteId || ''), enabled: Boolean(siteId), refetchInterval: interval });
  return { ...query, siteId };
}

function SectionFrame({ children }: { children: ReactNode }) { return <div className="workspace-page">{children}</div>; }
const Chart=lazy(()=>import('./history-chart'));
const explanation: Record<SensorCode,string>={ph:'Acidity or alkalinity',tds:'Dissolved minerals and salts',turbidity:'Water clarity',temperature:'Temperature of the water',water_level:'Depth at the monitor'};
function Trend({days}:{days:number}){
  const {siteId}=useActiveSite();
  const [sensor,setSensor]=useState<SensorCode>('ph');
  const [channel,setChannel]=useState('');
  const start=useMemo(()=>dateValue(days),[days]);
  const readings=useSiteReadings(siteId,start,undefined,{sensor_code:sensor});
  const devices=useSiteQuery('devices',waterGuardianApi.devices);
  const streams=new Map<string,{at:number;value:number|null}[]>();
  for(const batch of readings.data?.items||[]){
    for(const row of batch.readings){
      if(row.sensor_code!==sensor)continue;
      const name=JSON.stringify([batch.device_id,row.sensor_slot]);
      if(!streams.has(name)) streams.set(name,[]);
      streams.get(name)!.push({at:Date.parse(row.observed_at),value:row.quality_status==='valid'&&row.normalized_value!=null?Number(row.normalized_value):null});
    }
  }
  function channelName(key:string){
    const [id,slot]=JSON.parse(key) as [string,string|null];
    const device=devices.data?.find(d=>d.id===id);
    return (device?.display_name||'Monitor')+' · '+(slot||'default')+' · '+id.slice(0,8);
  }
  const names=[...streams.keys()];
  const active=names.includes(channel)?channel:names[0];
  const points=streams.get(active)?.sort((a,b)=>a.at-b.at)||[];
  const meta=sensorLabels[sensor];
  return <Panel className="workspace-panel">
    <div className="panel-heading"><div><h2>Changes over time</h2><p>{meta.label}{sensor==='ph'?'':' · '+meta.unit} · Last {days===1?'24 hours':days+' days'}</p></div>
    <label className="inline-select">Measurement<select value={sensor} onChange={e=>{setSensor(e.target.value as SensorCode);setChannel('');}}>{Object.entries(sensorLabels).map(([code,item])=><option key={code} value={code}>{item.label}</option>)}</select></label></div>
    {names.length>0&&<label className="inline-select">Sensor<select value={active} onChange={e=>setChannel(e.target.value)}>{names.map(n=><option key={n} value={n}>{channelName(n)}</option>)}</select></label>}
    {readings.isLoading?<Skeleton className="chart-skeleton"/>:readings.isError?<button className="text-link" onClick={()=>void readings.refetch()}>Trend unavailable. Try again</button>:points.some(p=>p.value!==null)?
    <Suspense fallback={<Skeleton className="chart-skeleton"/>}><Chart points={points} label={meta.label} unit={meta.unit}/></Suspense>:
    <EmptyState icon={Waves} title="No readings to plot" description="Choose another measurement or period. Trends appear after your monitor sends valid readings."/>}
    {readings.data?.next_cursor&&<p>Showing the latest 500 matching samples.</p>}
    {!!points.length&&<details><summary>View measurements by time</summary><DataTable label="Chart readings"><tbody>{points.map((p,i)=><tr key={i}><td>{formatDateTime(new Date(p.at).toISOString())}</td><td>{p.value??'Unavailable'} {meta.unit}</td></tr>)}</tbody></DataTable></details>}
  </Panel>;
}
export function MonitoringPage(){
  const {site,siteId}=useActiveSite();
  const [range,setRange]=useState(24);
  const start=useMemo(()=>dateValue(range/24),[range]);
  const readings=useSiteReadings(siteId,start,undefined);
  const summary=useSiteQuery('summary',waterGuardianApi.summary,60000);
  const live=useSiteRealtime(siteId);
  if(!site)return <NoSitePanel/>;
    const rows = readings.data?.items.flatMap((batch) => batch.readings.map((reading) => ({ ...reading, batch }))) || [];
  return <SectionFrame><PageHeading eyebrow={site.name} title="Water Quality" description="Latest readings from your monitors. These measurements alone cannot confirm drinking-water safety." icon={Activity}
    action={<label className="inline-select">Period<select value={range} onChange={e=>setRange(Number(e.target.value))}><option value={24}>24 hours</option><option value={72}>3 days</option><option value={168}>7 days</option></select></label>}/>
    {live==='reconnecting'&&<p role="status">Updates interrupted. Reconnecting…</p>}
    <Panel className="workspace-panel"><h2>Latest measurements</h2>
    {summary.isError?<button className="text-link" onClick={()=>void summary.refetch()}>Measurements unavailable. Try again</button>:summary.isLoading?<Skeleton className="skeleton--wide"/>:
    <dl className="quality-lines">{(Object.keys(sensorLabels) as SensorCode[]).map(code=>{
      const matches=summary.data?.readings.filter(r=>r.sensor_code===code&&r.source_kind==='hardware')??[];
      const row=matches.length===1?matches[0]:undefined;
      const age=row?Date.now()-Date.parse(row.observed_at):0;
      return <div key={code}><dt>{sensorLabels[code].label}<small>{explanation[code]}</small></dt>
      <dd>{row?<ValueText value={row.value} quality={row.quality_status} unit={row.unit}/>:<>— {sensorLabels[code].unit}</>}</dd>
      <dd>{row?(age>86400000||age<0?'Outdated or invalid time · ':'')+formatDateTime(row.observed_at):matches.length>1?'Multiple sensors · see details':'Waiting for a reading'}</dd></div>;
    })}</dl>}</Panel>
    <Trend days={range/24}/>
    <details className="fold"><summary>Sensor details and sample quality</summary>
      {readings.isLoading ? <Skeleton className="chart-skeleton" /> : readings.isError ? <p className="inline-error">Reading history could not be loaded.</p> : rows.length === 0 ? <EmptyState icon={Waves} title="No observations in this period" description="Try another period or check your monitor." /> : <DataTable label="Water reading history"><thead><tr><th>Observed</th><th>Sensor</th><th>Value</th><th>Quality</th><th>Source</th><th>Device</th></tr></thead><tbody>{rows.map((row) => <tr key={row.id}><td>{formatDateTime(row.observed_at)}</td><td>{sensorLabels[row.sensor_code || 'ph'].label}{row.sensor_slot ? ` · ${row.sensor_slot}` : ''}</td><td><ValueText value={row.normalized_value ?? row.raw_value} unit={row.normalized_unit || row.raw_unit} quality={row.quality_status} /></td><td><span className={`quality-tag ${row.quality_status === 'valid' ? 'quality-tag--observed' : ''}`}>{row.quality_status.replaceAll('_', ' ')}</span></td><td><SourceBadge source={row.batch.source_kind} /></td><td>{row.batch.device_id ? row.batch.device_id.slice(0, 8) : 'No device'}</td></tr>)}</tbody></DataTable>}
    {readings.data?.next_cursor&&<p>Latest 500 samples shown.</p>}</details></SectionFrame>;
}
export function PredictionsPage(){
  const {site}=useActiveSite();
  if(!site)return <NoSitePanel/>;
  return <SectionFrame><PageHeading eyebrow={site.name} title="Smart Insights" description="Practical guidance based on your latest readings and monitor status." icon={Sparkles}/>
    <Advice/>
    <Panel className="workspace-panel"><h2>Forecasts are unavailable</h2><p>No prediction model has been validated for this equipment. Follow changes in your recorded readings instead.</p><Link className="text-link" to="/monitoring">Explore water quality →</Link></Panel>
    <details className="fold"><summary>How guidance works</summary><p>We check alerts, monitor connectivity and recent readings against configured rules. These checks cannot establish drinking-water safety. Industrial limits depend on the process and site.</p></details>
  </SectionFrame>;
}

function EventDates({service=false}:{service?:boolean}){
  const [first,setFirst]=useState('');
  const max=new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,16);
  return <><TextField type="datetime-local" label={service?'Installed':'Started'} name="start" max={max} required onChange={e=>setFirst(e.target.value)}/>
    <TextField type="datetime-local" label={service?'Serviced':'Finished'} name="end" min={first} max={max} required/></>;
}
function dates(form:HTMLFormElement){
  const data=new FormData(form);
  return ['start','end'].map(field=>new Date(String(data.get(field))).toISOString());
}
export function PurificationPage() {
  const { site, siteId } = useActiveSite(); const client = useQueryClient(); const { pushToast } = useToast();
  const historyStart = useMemo(() => dateValue(90), []); const historyEnd = useMemo(() => isoNow(), []);
  const cycles = useSiteQuery('cycles', waterGuardianApi.cycles); const filters = useSiteQuery('filters', waterGuardianApi.filters); const maintenance = useSiteQuery('filter-maintenance', waterGuardianApi.filterMaintenance);
  const devices = useSiteQuery('devices', waterGuardianApi.devices); const readingHistory = useSiteReadings(siteId, historyStart, historyEnd);
  const [showCycle, setShowCycle] = useState(false); const [showMaintenance, setShowMaintenance] = useState(false);
  const canOperate = useAuthStore.getState().user?.global_roles.includes('admin') || siteId && useAuthStore.getState().user?.site_roles.some((membership) => membership.site_id === siteId && membership.role_code !== 'viewer');
  const cycleMutation = useMutation({ mutationFn: (body: Record<string, unknown>) => waterGuardianApi.createCycle(siteId || '', body), onSuccess: async () => { await client.invalidateQueries({ queryKey: ['cycles', siteId] }); setShowCycle(false); pushToast({ kind: 'success', title: 'Treatment history saved' }); }, onError: (error) => pushToast({ kind: 'error', title: 'Could not save treatment history', description: parseError(error) }) });
  const maintenanceMutation = useMutation({ mutationFn: (body: Record<string, unknown>) => waterGuardianApi.createFilterMaintenance(siteId || '', body), onSuccess: async () => { await client.invalidateQueries({ queryKey: ['filters', siteId] }); await client.invalidateQueries({ queryKey: ['filter-maintenance', siteId] }); setShowMaintenance(false); pushToast({ kind: 'success', title: 'Maintenance record saved' }); }, onError: (error) => pushToast({ kind: 'error', title: 'Could not save maintenance', description: parseError(error) }) });
  if (!site) return <SectionFrame><PageHeading eyebrow="TREATMENT RECORDS" title="Purification" description="Treatment history and filter service records." icon={Filter} /><NoSitePanel /></SectionFrame>;
  const batchSummary = (batchId: string | null) => {
    if (!batchId) return '—';
    const batch = readingHistory.data?.items.find((item) => item.id === batchId);
    if (!batch) return 'Sample unavailable';
    const values = batch.readings.map((reading) => `${sensorLabels[reading.sensor_code || 'ph'].label}: ${reading.quality_status === 'valid' ? `${reading.normalized_value ?? reading.raw_value ?? '—'} ${reading.normalized_unit || reading.raw_unit || ''}` : reading.quality_status.replaceAll('_', ' ')}`);
    return <span className="comparison-summary"><strong>{formatDateTime(batch.observed_at)}</strong><small>{values.join(' · ') || 'No sensor values in this batch'}</small><SourceBadge source={batch.source_kind} /></span>;
  };
  return <SectionFrame><PageHeading eyebrow={site.name} title="Purification" description="Check equipment records, plan service and review past treatment." icon={Filter}/>
    <section className="flow-sheet"><h2>System overview</h2><ol className="treatment-flow">
    <li><Droplet/>Monitoring<strong>{devices.isError?'Unavailable':devices.isPending?'Checking…':devices.data?.length?devices.data.length+' registered':'No monitor'}</strong></li>
    <li><Filter/>Filtration<strong>{filters.isError?'Unavailable':filters.isPending?'Checking…':filters.data?.length?filters.data.length+' recorded':'No filter record'}</strong></li>
    <li><ShieldCheck/>Treatment<strong>Live status unavailable</strong></li></ol>
    <p>Physical controls are locked until hardware validation. Recording an event only updates history.</p></section>
    <Advice compact/>

    {canOperate?<div className="page-actions"><Button variant="secondary" disabled={!devices.data?.length} onClick={()=>setShowMaintenance(!showMaintenance)}><Plus size={16}/>Record filter service</Button><Button onClick={()=>setShowCycle(!showCycle)}><Plus size={16}/>Record treatment</Button></div>:<p>Ask a site operator to update these records.</p>}
    {canOperate&&!devices.data?.length&&<Link className="text-link" to="/devices">Register a monitor before recording filter service →</Link>}
    {showCycle && <CycleForm devices={devices.data || []} siteId={siteId || ''} busy={cycleMutation.isPending} onCancel={() => setShowCycle(false)} onSubmit={(body) => cycleMutation.mutate(body)} />}
    {showMaintenance && <MaintenanceForm devices={devices.data || []} busy={maintenanceMutation.isPending} onCancel={() => setShowMaintenance(false)} onSubmit={(body) => maintenanceMutation.mutate(body)} />}
    <Panel className="workspace-panel"><div className="panel-heading"><div><h2>Treatment history</h2><p>Compare samples taken before and after a recorded treatment.</p></div></div>{cycles.isLoading ? <Skeleton className="skeleton--row" /> : cycles.isError ? <p className="inline-error">Treatment history could not be loaded.</p> : cycles.data?.length ? <DataTable label="Purification cycle history"><thead><tr><th>Started</th><th>Status</th><th>Method</th><th>Before</th><th>After</th></tr></thead><tbody>{cycles.data.map((cycle) => <tr key={cycle.id}><td>{formatDateTime(cycle.started_at)}</td><td>{cycle.status}</td><td>{cycle.treatment_method || 'Not recorded'}</td><td>{batchSummary(cycle.before_reading_batch_id)}</td><td>{batchSummary(cycle.after_reading_batch_id)}</td></tr>)}</tbody></DataTable> : <EmptyState icon={ClipboardList} title="No treatment cycles recorded" description="Completed treatments will appear here." />}</Panel>
    <Panel className="workspace-panel"><div className="panel-heading"><div><h2>Filter assemblies</h2><p>Installed equipment and its latest recorded service</p></div></div>{filters.isLoading ? <Skeleton className="skeleton--row" /> : filters.isError ? <p className="inline-error">Filter records could not be loaded.</p> : filters.data?.length ? <DataTable label="Filter assembly status"><thead><tr><th>Filter</th><th>Device</th><th>Serial</th><th>Installed</th><th>Latest service</th></tr></thead><tbody>{filters.data.map((item) => <tr key={item.id}><td>{item.filter_type}</td><td>{item.device_name}</td><td>{item.serial_number || 'Not recorded'}</td><td>{formatDateTime(item.installed_at)}</td><td>{item.last_maintenance_action ? `${item.last_maintenance_action} · ${formatDateTime(item.last_maintenance_at)}` : 'No service record'}</td></tr>)}</tbody></DataTable> : <EmptyState icon={Filter} title="No filter assemblies recorded" description="A filter assembly appears after a service record is added." />}</Panel>
    <Panel className="workspace-panel"><div className="panel-heading"><div><h2>Filter service history</h2><p>Inspections, cleaning and replacements</p></div></div>{maintenance.isLoading?<Skeleton className="skeleton--row"/>:maintenance.isError?<p>Service records unavailable.</p>:maintenance.data?.length ? <DataTable label="Filter maintenance history"><thead><tr><th>Date</th><th>Action</th><th>Notes</th></tr></thead><tbody>{maintenance.data.map((event) => <tr key={event.id}><td>{formatDateTime(event.performed_at)}</td><td>{event.action}</td><td>{event.notes || '—'}</td></tr>)}</tbody></DataTable> : <EmptyState icon={ClipboardList} title="No service events" description="Record a service visit to start your history." />}</Panel>
  </SectionFrame>;
}

function CycleForm({ devices, siteId, busy, onCancel, onSubmit }: { devices: Device[]; siteId: string; busy: boolean; onCancel: () => void; onSubmit: (body: Record<string, unknown>) => void }) {
  const [method, setMethod] = useState(''); const [device, setDevice] = useState(''); const [notes, setNotes] = useState(''); const [beforeId, setBeforeId] = useState(''); const [afterId, setAfterId] = useState('');
  const start = useMemo(() => dateValue(90), []); const end = useMemo(() => isoNow(), []); const readings = useSiteReadings(siteId, start, end);
  const batches = readings.data?.items || [];
  return <Panel className="form-panel"><div className="panel-heading"><div><h2>Record a treatment cycle</h2><p>Use the actual local start and finish times.</p></div><button className="icon-button" aria-label="Close" onClick={onCancel}><X size={17} /></button></div><form className="form-grid" onSubmit={(event) => { event.preventDefault(); const [from,to]=dates(event.currentTarget); onSubmit({ device_id: device || null, started_at: from, ended_at: to, status: 'completed', treatment_method: method.trim() || null, before_reading_batch_id: beforeId || null, after_reading_batch_id: afterId || null, notes: notes.trim() || null }); }}><EventDates/><label className="field"><span className="field__label">Device (optional)</span><select className="field__input" value={device} onChange={(event) => setDevice(event.target.value)}><option value="">No device</option>{devices.map((item) => <option key={item.id} value={item.id}>{item.display_name}</option>)}</select></label><TextField required label="Treatment method" value={method} onChange={(event) => setMethod(event.target.value)} placeholder="Recorded treatment process" /><label className="field"><span className="field__label">Before reading batch (optional)</span><select className="field__input" value={beforeId} onChange={(event) => setBeforeId(event.target.value)}><option value="">No linked batch</option>{batches.map((batch) => <option key={batch.id} value={batch.id}>{formatDateTime(batch.observed_at)} · {batch.source_kind} · {batch.id.slice(0, 8)}</option>)}</select></label><label className="field"><span className="field__label">After reading batch (optional)</span><select className="field__input" value={afterId} onChange={(event) => setAfterId(event.target.value)}><option value="">No linked batch</option>{batches.map((batch) => <option key={batch.id} value={batch.id}>{formatDateTime(batch.observed_at)} · {batch.source_kind} · {batch.id.slice(0, 8)}</option>)}</select></label><label className="field form-grid__wide"><span className="field__label">Notes</span><textarea className="field__input form-textarea" value={notes} onChange={(event) => setNotes(event.target.value)} maxLength={2000} /></label><div className="form-actions"><Button type="button" variant="quiet" onClick={onCancel}>Cancel</Button><Button type="submit" busy={busy}>Save history</Button></div></form></Panel>;
}

function MaintenanceForm({ devices, busy, onCancel, onSubmit }: { devices: Device[]; busy: boolean; onCancel: () => void; onSubmit: (body: Record<string, unknown>) => void }) {
  const [device, setDevice] = useState(devices[0]?.id || ''); const [type, setType] = useState(''); const [action, setAction] = useState<'inspection' | 'replacement' | 'cleaning' | 'other'>('inspection'); const [notes, setNotes] = useState('');
  return <Panel className="form-panel"><div className="panel-heading"><div><h2>Record filter maintenance</h2><p>Enter a service event performed outside this application.</p></div><button className="icon-button" aria-label="Close" onClick={onCancel}><X size={17} /></button></div><form className="form-grid" onSubmit={(event) => { event.preventDefault(); const [from,to]=dates(event.currentTarget); onSubmit({ device_id: device, filter_type: type.trim(), installed_at: from, performed_at: to, action, notes: notes.trim() || null }); }}><EventDates service/><label className="field"><span className="field__label">Device</span><select required className="field__input" value={device} onChange={(event) => setDevice(event.target.value)}><option value="">Select a device</option>{devices.map((item) => <option key={item.id} value={item.id}>{item.display_name}</option>)}</select></label><TextField label="Filter type" value={type} onChange={(event) => setType(event.target.value)} required placeholder="Filter assembly name" /><label className="field"><span className="field__label">Action</span><select className="field__input" value={action} onChange={(event) => setAction(event.target.value as typeof action)}><option value="inspection">Inspection</option><option value="replacement">Replacement</option><option value="cleaning">Cleaning</option><option value="other">Other</option></select></label><label className="field form-grid__wide"><span className="field__label">Notes</span><textarea className="field__input form-textarea" value={notes} onChange={(event) => setNotes(event.target.value)} maxLength={2000} /></label><div className="form-actions"><Button type="button" variant="quiet" onClick={onCancel}>Cancel</Button><Button type="submit" busy={busy} disabled={!device}>Save maintenance</Button></div></form></Panel>;
}
export function DevicesPage() {
  const { site, siteId } = useActiveSite(); const client = useQueryClient(); const { pushToast } = useToast();
  useSiteRealtime(siteId);
  const status = useSiteQuery('devices-online',id=>apiRequest<{online:string[]}>('/sites/'+id+'/connectivity'),60000);
  const devices = useSiteQuery('devices', waterGuardianApi.devices); const user = useAuthStore((state) => state.user);
  const canManage = Boolean(user?.global_roles.includes('admin')||siteId && user?.site_roles.some((membership) => membership.site_id === siteId && membership.role_code !== 'viewer'));
  const [name, setName] = useState(''); const [firmware, setFirmware] = useState(''); const [credential, setCredential] = useState<{ name: string; key: string; secret: string } | null>(null); const [expanded, setExpanded] = useState<string | null>(null);
  const create = useMutation({ mutationFn: () => waterGuardianApi.createDevice(siteId || '', { display_name: name.trim(), firmware_version: firmware.trim() || undefined }), onSuccess: async (item) => { setCredential({ name: item.display_name, key: item.device_key_id, secret: item.device_secret }); setName(''); setFirmware(''); void client.invalidateQueries({queryKey:['summary',siteId]}); await client.invalidateQueries({ queryKey: ['devices', siteId] }); }, onError: (error) => pushToast({ kind: 'error', title: 'Device registration failed', description: parseError(error) }) });
  const rotate = useMutation({ mutationFn: (id: string) => waterGuardianApi.rotateDeviceCredential(siteId || '', id), onSuccess: (item) => setCredential({ name: item.display_name, key: item.device_key_id, secret: item.device_secret }), onError: (error) => pushToast({ kind: 'error', title: 'Credential rotation failed', description: parseError(error) }) });
  if (!site) return <SectionFrame><PageHeading eyebrow="HARDWARE INVENTORY" title="Devices and sensors" description="ESP32 device credentials and configured sensor inventory." icon={Cpu} /><NoSitePanel /></SectionFrame>;
  return <SectionFrame><PageHeading eyebrow={site.name} title="My Devices" description="Connect your water monitor and check its sensors." icon={Cpu}/>
    <section className="flow-sheet"><h2>Connecting a monitor</h2>
    <ol className="steps"><li><strong>Register</strong>Give your physical monitor a name. Registration alone won’t bring it online.</li><li><strong>Connect</strong>Have your installer save the one-time credentials on the monitor and configure its network.</li><li><strong>Verify</strong>Check the last contact time, add calibrated sensors and confirm the first reading.</li></ol>
    <p>{canManage?'Automatic discovery is unavailable. You can return here when your hardware arrives.':'A site operator can register monitors and configure sensors.'}</p></section>
    {canManage && <details className="fold"><summary>Register a monitor</summary><Panel className="form-panel"><h2>Register a device</h2><p className="panel-subtitle">Credentials are displayed once after creation. Store them in the device setup securely.</p><form className="device-create-form" onSubmit={(event) => { event.preventDefault(); create.mutate(); }}><TextField pattern={'.*\\S.*'} label="Device name" value={name} onChange={(event) => setName(event.target.value)} required maxLength={160} placeholder="For example: Main intake ESP32" /><TextField label="Firmware version (optional)" value={firmware} onChange={(event) => setFirmware(event.target.value)} maxLength={64} placeholder="Version" /><Button type="submit" busy={create.isPending}><Plus size={16} /> Register device</Button></form></Panel></details>}
    {credential && <Panel className="credential-panel"><div><p className="eyebrow">ONE-TIME DEVICE CREDENTIAL</p><h2>{credential.name}</h2><p>Copy the secret now. You won’t see the secret again after closing this panel.</p></div><code>{credential.key}</code><code>{credential.secret}</code><Button variant="secondary" size="small" onClick={() => void (navigator.clipboard ? navigator.clipboard.writeText(`${credential.key}\n${credential.secret}`) : Promise.reject()).then(() => pushToast({ kind: 'success', title: 'Credential copied' })).catch(()=>pushToast({kind:'error',title:'Select and copy the credentials manually'}))}><Download size={15} /> Copy credentials</Button><button className="icon-button" aria-label="Hide credentials" onClick={() => setCredential(null)}><X size={17} /></button></Panel>}
    {devices.isLoading ? <Skeleton className="skeleton--wide" /> : devices.isError ? <ApiErrorPanel title="Devices could not be loaded" /> : devices.data?.length ? devices.data.map((device) => <DeviceRecord online={status.isError||!status.data?undefined:status.data.online.includes(device.id)} key={device.id} device={device} siteId={siteId || ''} canManage={canManage} expanded={expanded === device.id} onToggle={() => setExpanded(expanded === device.id ? null : device.id)} onRotate={() => {if(window.confirm('Replace the key? The old key will stop working immediately.'))rotate.mutate(device.id);}} rotateBusy={rotate.isPending} />) : <Panel><EmptyState icon={Cpu} title="No devices registered" description="Once registered, monitors and their last contact times will appear here." /></Panel>}

  </SectionFrame>;
}

function DeviceRecord({ online, device, siteId, canManage, expanded, onToggle, onRotate, rotateBusy }: { online?:boolean; device: Device; siteId: string; canManage: boolean; expanded: boolean; onToggle: () => void; onRotate: () => void; rotateBusy: boolean }) {
  const { pushToast } = useToast(); const client = useQueryClient(); const sensors = useQuery({ queryKey: ['sensors', siteId, device.id], queryFn: () => waterGuardianApi.sensors(siteId, device.id), enabled: expanded });
  const [sensorCode, setSensorCode] = useState<SensorCode>('ph'); const [slot, setSlot] = useState('default'); const [model, setModel] = useState('');
  const addSensor = useMutation({ mutationFn: () => waterGuardianApi.addSensor(siteId, device.id, { sensor_code: sensorCode, sensor_slot: slot.trim(), model: model.trim() || undefined }), onSuccess: async () => { await client.invalidateQueries({ queryKey: ['sensors', siteId, device.id] }); pushToast({ kind: 'success', title: 'Sensor configuration saved' }); }, onError: (error) => pushToast({ kind: 'error', title: 'Sensor configuration failed', description: parseError(error) }) });
  const enabled = useMutation({ mutationFn: (value: boolean) => waterGuardianApi.updateDevice(siteId, device.id, { enabled: value }), onSuccess: async () => { await Promise.all(['devices','devices-online','summary'].map(key=>client.invalidateQueries({queryKey:[key,siteId]}))); }, onError: (error) => pushToast({ kind: 'error', title: 'Device update failed', description: parseError(error) }) });
  return <Panel className="device-record"><div className="device-record__head"><div className="device-record__icon"><Cpu size={21} /></div><div className="device-record__identity"><h2>{device.display_name}</h2><p>{device.last_seen_at?'Last contact recorded':'No contact yet'}</p></div><span className={`device-status device-status--${device.status}`}>{device.status==='disabled'?'Disabled':online===undefined?'Connection unknown':online?'Online':'Offline'}</span><span className="device-record__last-seen">Last seen<br /><strong>{device.last_seen_at?formatDateTime(device.last_seen_at):'Never'}</strong></span><button className="icon-button" aria-label={`Show sensors for ${device.display_name}`} onClick={onToggle}><ChevronDown size={19} /></button></div>
    <div className="device-record__meta"><span>Firmware: {device.firmware_version || 'Not reported'}</span><span>{device.last_seen_at?"Check Water Quality for the latest sample":"Waiting for the first connection"}</span></div>
    <div className="device-record__actions"><Button variant="secondary" size="small" onClick={onToggle}>{expanded ? 'Hide sensor inventory' : 'Configure sensors'}</Button>{canManage && <><Button variant="quiet" size="small" onClick={onRotate} busy={rotateBusy}><RefreshCw size={14} /> Rotate key</Button><Button variant="quiet" size="small" disabled={enabled.isPending} onClick={() => {if(device.status==='disabled'||window.confirm('Disable this monitor? New readings will stop.'))enabled.mutate(device.status==='disabled');}} >{device.status === 'disabled' ? 'Enable device' : 'Disable device'}</Button></>}</div>
    {expanded && <div className="sensor-inventory"><h3>Sensor inventory</h3>{sensors.isLoading ? <Skeleton className="skeleton--row" /> : sensors.isError ? <p className="inline-error">Sensor inventory is unavailable.</p> : sensors.data?.length ? <ul>{sensors.data.map((sensor) => <li key={sensor.id}><span>{sensorLabels[sensor.sensor_code].label}</span><small>{sensor.sensor_slot} · {sensor.canonical_unit} · {sensor.model || 'Model not recorded'}</small></li>)}</ul> : <p className="panel-subtitle">No sensors configured for this device.</p>}
      {canManage && <form className="sensor-add-form" onSubmit={(event) => { event.preventDefault(); addSensor.mutate(); }}><label className="field"><span className="field__label">Sensor</span><select className="field__input" value={sensorCode} onChange={(event) => setSensorCode(event.target.value as SensorCode)}>{Object.entries(sensorLabels).map(([code, item]) => <option key={code} value={code}>{item.label}</option>)}</select></label><TextField label="Slot" value={slot} onChange={(event) => setSlot(event.target.value)} required /><TextField label="Model (optional)" value={model} onChange={(event) => setModel(event.target.value)} /><Button type="submit" size="small" busy={addSensor.isPending}><Plus size={14} /> Add sensor</Button></form>}
    </div>}
  </Panel>;
}

export function ReportsPage() {
  const { site, siteId } = useActiveSite(); const [days, setDays] = useState(7);
  const windowRange = useMemo(() => ({start:dateValue(days),end:isoNow()}), [days,siteId]); const {start,end}=windowRange;
  const report = useQuery({ queryKey: ['reports', siteId, start, end], queryFn: () => waterGuardianApi.readingStatistics(siteId || '', start, end), enabled: Boolean(siteId) });
  const data = report.data || [];
  const csv = useMemo(() => ['Sensor,Unit,Count,Minimum,Mean,Maximum', ...data.map((row) => [row.sensor_code, row.unit, row.count, row.minimum ?? '', row.mean ?? '', row.maximum ?? ''].join(','))].join('\n'), [data]);
  const downloadCsv = () => {
    if (!data.length) return;
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    const anchor = document.createElement('a'); anchor.href = url; anchor.download = `water-reading-summary-${days}d.csv`; anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const [category,setCategory]=useState('Measurements');
  const cycles=useSiteQuery('cycles',waterGuardianApi.cycles);
  const visits=useSiteQuery('filter-maintenance',waterGuardianApi.filterMaintenance);
  const alerts=useSiteQuery('history-alerts',waterGuardianApi.alerts);
  const selected=category==='Treatment'?cycles:category==='Maintenance'?visits:alerts;
  const events=(category==='Treatment'?cycles.data?.map(e=>[e.started_at,e.treatment_method||'Treatment',e.status]):
    category==='Maintenance'?visits.data?.map(e=>[e.performed_at,e.action,e.notes||'']):
    alerts.data?.map(e=>[e.created_at,e.title,e.status]))?.filter(([timestamp])=>Date.parse(timestamp)>=Date.parse(start)&&Date.parse(timestamp)<=Date.parse(end));
  if (!site) return <SectionFrame><PageHeading eyebrow="SITE ANALYTICS" title="History" description="Aggregates calculated from stored site observations." icon={LineChart} /><NoSitePanel /></SectionFrame>;
  return <SectionFrame><PageHeading eyebrow={site.site_type === 'industrial' ? 'INDUSTRIAL ANALYTICS' : 'SITE ANALYTICS'} title="History" description="Review measurements, treatment, service and alerts for this site." icon={LineChart} action={<label className="inline-select"><span>Period</span><select value={days} onChange={(event) => setDays(Number(event.target.value))}><option value={1}>24 hours</option><option value={7}>7 days</option><option value={30}>30 days</option></select></label>} />
    <div className="switches" role="group" aria-label="History category">{['Measurements','Treatment','Maintenance','Alerts'].map(c=><button key={c} aria-pressed={category===c} onClick={()=>setCategory(c)}>{c}</button>)}</div>
    {category==='Measurements'?<>
    <Panel className="workspace-panel"><div className="panel-heading"><div><h2>Measurement summary</h2><p>Based on valid monitor readings in the selected period.</p></div><Button variant="secondary" size="small" onClick={downloadCsv} disabled={!data.length || report.isError}><Download size={15} /> Export CSV</Button></div>{report.isLoading ? <Skeleton className="skeleton--row" /> : report.isError ? <p className="inline-error">Reading report could not be loaded.</p> : data.length ? <DataTable label="Sensor measurement summary"><thead><tr><th>Measurement</th><th>Unit</th><th>Samples</th><th>Minimum</th><th>Mean</th><th>Maximum</th></tr></thead><tbody>{data.map((row) => <tr key={row.sensor_code}><td>{sensorLabels[row.sensor_code].label}</td><td>{row.unit}</td><td>{row.count}</td><td>{row.minimum ?? '—'}</td><td>{row.mean ?? '—'}</td><td>{row.maximum ?? '—'}</td></tr>)}</tbody></DataTable> : <EmptyState icon={LineChart} title="No reportable readings" description="The selected time range has no valid observations. Try a longer period." />}</Panel>
    <Trend days={days}/></>:<Panel className="workspace-panel"><h2>{category}</h2><p>Recent records in this period, limited to the latest entries returned for your site.</p>
    {selected.isLoading?<Skeleton className="skeleton--row"/>:selected.isError?<button className="text-link" onClick={()=>void selected.refetch()}>Couldn’t load records. Try again</button>:events?.length?
    <DataTable label={category}><thead><tr><th>Date</th><th>Event</th><th>Details</th></tr></thead><tbody>{events.map(([date,label,detail],i)=><tr key={i}><td>{formatDateTime(date)}</td><td>{label}</td><td>{detail}</td></tr>)}</tbody></DataTable>:<p>No records found in this period.</p>}
    <Link className="text-link" to={category==='Alerts'?'/alerts':'/purification'}>Review {category.toLowerCase()} →</Link></Panel>}
  </SectionFrame>;
}
export function AlertsPage() {
  const { site, siteId } = useActiveSite(); const client = useQueryClient(); const { pushToast } = useToast(); const [filter, setFilter] = useState<'all' | 'open' | 'acknowledged' | 'resolved'>('all');
  const alerts = useQuery({ queryKey: ['alerts', siteId, filter], queryFn: () => waterGuardianApi.alerts(siteId || '', filter === 'all' ? undefined : filter), enabled: Boolean(siteId), refetchInterval: 30_000 }); const notifications = useSiteQuery('notifications', (id) => waterGuardianApi.notifications(id, false), 30_000);
  const invalidate = async () => { await Promise.all(['alerts','history-alerts','summary'].map(key=>client.invalidateQueries({queryKey:[key,site?.id]}))); await client.invalidateQueries({ queryKey: ['notifications', site?.id] }); };
  const ack = useMutation({ mutationFn: (id: string) => waterGuardianApi.acknowledgeAlert(site?.id || '', id), onSuccess: invalidate, onError: (error) => pushToast({ kind: 'error', title: 'Alert could not be acknowledged', description: parseError(error) }) });
  const resolve = useMutation({ mutationFn: (id: string) => waterGuardianApi.resolveAlert(site?.id || '', id), onSuccess: invalidate, onError: (error) => pushToast({ kind: 'error', title: 'Alert could not be resolved', description: parseError(error) }) });
  const markRead = useMutation({ mutationFn: waterGuardianApi.markNotificationRead, onSuccess: invalidate, onError: (error) => pushToast({ kind: 'error', title: 'Notification could not be updated', description: parseError(error) }) });
  if (!site) return <SectionFrame><PageHeading eyebrow="SITE ACTIVITY" title="Notifications" description="Review updates for this site." icon={Bell} /><NoSitePanel /></SectionFrame>;
  const canManage = useAuthStore.getState().user?.global_roles.includes('admin')||useAuthStore.getState().user?.site_roles.some((membership) => membership.site_id === site.id && membership.role_code !== 'viewer');
  return <SectionFrame><PageHeading eyebrow="SITE ACTIVITY" title="Notifications" description="Review event history and mark your notifications as read." icon={Bell} action={<label className="inline-select"><span>Status</span><select value={filter} onChange={(event) => setFilter(event.target.value as typeof filter)}><option value="all">All alerts</option><option value="open">Open</option><option value="acknowledged">Acknowledged</option><option value="resolved">Resolved</option></select></label>} />
    <Panel className="workspace-panel"><div className="panel-heading"><div><h2>Alerts</h2><p>Review open issues first. Mark them resolved only after checking the cause.</p></div></div>{alerts.isLoading ? <Skeleton className="skeleton--row" /> : alerts.isError ? <p className="inline-error">Alerts are unavailable.</p> : alerts.data?.length ? <div className="alert-list">{alerts.data.map((alert: AlertRecord) => <article className="alert-row" key={alert.id}><span className={`alert-severity alert-severity--${alert.severity}`}><AlertTriangle size={17} /></span><div className="alert-row__copy"><div><h3>{alert.title}</h3><span className={`alert-state alert-state--${alert.status}`}>{alert.status}</span><span className={`alert-state alert-state--${alert.severity}`}>{alert.severity}</span></div><p>{alert.description || 'No additional details were recorded.'}</p><small>{alert.status==='resolved'?'Resolved':alert.severity==='critical'?'Monitoring or treatment may be affected. Contact the site operator now.':alert.severity==='warning'?'Check the monitor and verify the reading before relying on it.':'Review this update with your site team.'} · {formatDateTime(alert.created_at)}</small></div><div className="alert-row__actions">{canManage && alert.status === 'open' && <Button size="small" variant="secondary" disabled={ack.isPending} onClick={() => ack.mutate(alert.id)}>Acknowledge</Button>}{canManage && alert.status !== 'resolved' && <Button size="small" variant="quiet" disabled={resolve.isPending} onClick={() => resolve.mutate(alert.id)}>Resolve</Button>}</div></article>)}</div> : <EmptyState icon={Check} title="No alerts in this view" description="There are no matching alerts for this site." />}</Panel>
    <Panel className="workspace-panel"><div className="panel-heading"><div><h2>Your notifications</h2><p>Marking a message read does not resolve an alert.</p></div></div>{notifications.isLoading ? <Skeleton className="skeleton--row" /> : notifications.isError ? <p className="inline-error">Notifications are unavailable.</p> : notifications.data?.length ? <DataTable label="User notifications"><thead><tr><th>Created</th><th>Channel</th><th>Delivery</th><th>Alert</th><th>Read status</th><th></th></tr></thead><tbody>{notifications.data.map((item) => <tr key={item.id}><td>{formatDateTime(item.created_at)}</td><td>{item.channel}</td><td>{item.delivery_status}</td><td>{item.alert_id ? alerts.data?.find(a=>a.id===item.alert_id)?.title||'Site alert' : '—'}</td><td>{item.read_at ? `Read ${formatDateTime(item.read_at)}` : 'Unread'}</td><td>{!item.read_at && <Button size="small" variant="quiet" disabled={markRead.isPending} onClick={() => markRead.mutate(item.id)}>Mark read</Button>}</td></tr>)}</tbody></DataTable> : <EmptyState icon={Bell} title="No notifications" description="Your updates will appear here." />}</Panel>
  </SectionFrame>;
}

export function Provisioning(){
  const user=useAuthStore(s=>s.user);
  const refreshUser=useAuthStore(s=>s.refreshUser);
  const client=useQueryClient();
  const {pushToast}=useToast();
  const requests = useQuery({ queryKey: ['admin-provisioning-requests'], queryFn: () => waterGuardianApi.adminProvisioningRequests(), enabled: Boolean(user?.global_roles.includes('admin')) });
  const review = useMutation({ mutationFn: ({ id, approve }: { id: string; approve: boolean }) => approve ? waterGuardianApi.approveProvisioningRequest(id) : waterGuardianApi.rejectProvisioningRequest(id), onSuccess: async () => { await client.invalidateQueries({ queryKey: ['admin-provisioning-requests'] }); await client.invalidateQueries({ queryKey: ['sites'] }); await refreshUser(); pushToast({ kind: 'success', title: 'Provisioning request updated' }); }, onError: (error) => pushToast({ kind: 'error', title: 'Request review failed', description: parseError(error) }) });
  return <AdminProvisioningQueue requests={requests.data || []} loading={requests.isLoading} error={requests.isError} busy={review.isPending} onReview={(id, approve) => review.mutate({ id, approve })} />;
}
export function SettingsPage() {
  const user = useAuthStore((state) => state.user); const refreshUser = useAuthStore((state) => state.refreshUser); const { site, siteId } = useActiveSite(); const client = useQueryClient(); const { pushToast } = useToast();
  const theme = useUiStore((state) => state.theme); const setTheme = useUiStore((state) => state.setTheme);
  const [displayName, setDisplayName] = useState(user?.display_name || ''); const [currentPassword, setCurrentPassword] = useState(''); const [newPassword, setNewPassword] = useState(''); const [memberEmail, setMemberEmail] = useState(''); const [memberRole, setMemberRole] = useState<'operator' | 'viewer'>('viewer');
  const [section,setSection]=useState('Account');
  const requests=useQuery({queryKey:['my-provisioning-requests'],queryFn:waterGuardianApi.myProvisioningRequests,enabled:!site});
  const memberships = useQuery({ queryKey: ['memberships', siteId], queryFn: () => waterGuardianApi.memberships(siteId || ''), enabled: Boolean(siteId && (user?.global_roles.includes("admin")||user?.site_roles.some(r=>r.site_id===siteId&&r.role_code==="owner"))) });
  const profileUpdate = useMutation({ mutationFn: () => apiRequest('/auth/me', { method: 'PATCH', body: JSON.stringify({ display_name: displayName.trim() }) }), onSuccess: async () => { await refreshUser(); pushToast({ kind: 'success', title: 'Profile updated' }); }, onError: (error) => pushToast({ kind: 'error', title: 'Profile update failed', description: parseError(error) }) });
  const passwordUpdate = useMutation({ mutationFn: () => apiRequest<void>('/auth/password', { method: 'POST', body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }) }), onSuccess: () => { setCurrentPassword(''); setNewPassword(''); pushToast({ kind: 'success', title: 'Password changed', description: 'Use your new password the next time you sign in.' }); }, onError: (error) => pushToast({ kind: 'error', title: 'Password change failed', description: parseError(error) }) });
  const addMember = useMutation({ mutationFn: () => waterGuardianApi.addMembership(siteId || '', memberEmail.trim(), memberRole), onSuccess: async () => { setMemberEmail(''); await client.invalidateQueries({ queryKey: ['memberships', siteId] }); await refreshUser(); pushToast({ kind: 'success', title: 'Site membership added' }); }, onError: (error) => pushToast({ kind: 'error', title: 'Could not add member', description: parseError(error) }) });
  const removeMember = useMutation({ mutationFn: (memberId: string) => waterGuardianApi.removeMembership(siteId || '', memberId), onSuccess: async () => { await client.invalidateQueries({ queryKey: ['memberships', siteId] }); await refreshUser(); pushToast({ kind: 'success', title: 'Site membership removed' }); }, onError: (error) => pushToast({ kind: 'error', title: 'Could not remove member', description: parseError(error) }) });
  const role = user?.global_roles.includes('admin') ? 'System administrator' : user?.site_roles.find((item) => item.site_id === siteId)?.role_code || 'No site role';
  const canManageMembers = Boolean(user?.global_roles.includes('admin') || user?.site_roles.some((item) => item.site_id === siteId && item.role_code === 'owner'));
  return <SectionFrame><PageHeading eyebrow="PERSONAL PREFERENCES" title="Settings" description="Manage your profile, account security, site membership and display preferences." icon={Settings2} />
    <div className="switches" role="group" aria-label="Settings category">{['Account','Appearance','Notifications','Site & devices'].map(c=><button key={c} aria-pressed={section===c} onClick={()=>setSection(c)}>{c}</button>)}</div>
    {section==='Account'&&<>
    <Panel className="workspace-panel settings-workspace"><div className="panel-heading"><div><h2>Profile</h2><p>Your name and sign-in address</p></div><span className="role-chip">{role}</span></div><form className="settings-form" onSubmit={(event) => { event.preventDefault(); profileUpdate.mutate(); }}><TextField label="Display name" value={displayName} onChange={(event) => setDisplayName(event.target.value)} required maxLength={160} /><TextField label="Email address" value={user?.email || ''} readOnly /><Button type="submit" busy={profileUpdate.isPending}>Save profile</Button></form><div className="settings-site-note"><Factory size={16} /><span>{site ? `${site.name} · ${site.site_type} · ${site.timezone_name}` : 'No active site is selected'}<small>Your access depends on your role at this site.</small></span></div></Panel>
    <Panel className="workspace-panel settings-workspace"><div className="panel-heading"><div><h2>Password and security</h2><p>Use a unique password that you don’t use elsewhere.</p></div><LockKeyhole size={20} /></div><form className="form-grid settings-form" onSubmit={(event) => { event.preventDefault(); passwordUpdate.mutate(); }}><TextField type="password" label="Current password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} required autoComplete="current-password" /><TextField type="password" label="New password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} required minLength={12} autoComplete="new-password" hint="Use at least 12 characters." /><div className="form-actions"><Button type="submit" busy={passwordUpdate.isPending}><KeyRound size={15} /> Change password</Button></div></form></Panel>
    </>}
    {section==='Appearance'&&<Panel className="workspace-panel settings-workspace"><div className="panel-heading"><div><h2>Appearance</h2><p>Choose a display theme for this browser.</p></div></div><div className="theme-choice" role="group" aria-label="Theme"><button className={`theme-choice__option${theme === 'light' ? ' theme-choice__option--selected' : ''}`} onClick={() => setTheme('light')} aria-pressed={theme === 'light'}>Pearl light</button><button className={`theme-choice__option${theme === 'dark' ? ' theme-choice__option--selected' : ''}`} onClick={() => setTheme('dark')} aria-pressed={theme === 'dark'}>Deep water</button></div></Panel>}
    {section==='Notifications'&&<NotificationSettings/>}
    {section==='Site & devices'&&<>
    {site&&<Panel className="workspace-panel"><h2>{site.name}</h2><p>{site.timezone_name} · {role}</p><Link className="text-link" to="/devices">Manage monitors and sensors →</Link></Panel>}
    {canManageMembers && site && <Panel className="workspace-panel settings-workspace"><div className="panel-heading"><div><h2>Site membership</h2><p>Grant access only within {site.name}. Viewers can read data. Operators can also manage equipment.</p></div></div><form className="member-add-form" onSubmit={(event) => { event.preventDefault(); addMember.mutate(); }}><TextField label="Existing account email" value={memberEmail} onChange={(event) => setMemberEmail(event.target.value)} required type="email" placeholder="operator@example.com" /><label className="field"><span className="field__label">Site role</span><select className="field__input" value={memberRole} onChange={(event) => setMemberRole(event.target.value as typeof memberRole)}><option value="viewer">Viewer</option><option value="operator">Operator</option></select></label><Button type="submit" busy={addMember.isPending}><Plus size={15} /> Add member</Button></form>{memberships.isLoading ? <Skeleton className="skeleton--row" /> : memberships.isError ? <p className="inline-error">Memberships could not be loaded.</p> : <div className="member-list">{(memberships.data || []).map((member: Membership) => <div key={member.id} className="member-row"><div><strong>{member.display_name}</strong><small>{member.user_email}</small></div><span className="role-chip">{member.role_code}</span>{member.role_code !== 'owner' && <Button size="small" variant="quiet" onClick={() => removeMember.mutate(member.user_id)} disabled={removeMember.isPending}>Remove</Button>}</div>)}</div>}</Panel>}
    {!site&&<Panel className="workspace-panel"><h2>Site access</h2>{requests.isLoading?'Checking your request…':requests.isError?'Could not load requests.':requests.data?.length?requests.data.map(r=><p key={r.id}>{r.site_name} · {r.status}</p>):<p>You don’t have a site yet.</p>}
    {!requests.data?.some(r=>r.status==='pending')&&<Link className="text-link" to="/welcome">Open setup →</Link>}</Panel>}
    </>}
  </SectionFrame>;
}
function NotificationSettings(){
  const user=useAuthStore(s=>s.user);
  const client=useQueryClient();
  const key=['show-unread',user?.id];
  const pref=useQuery({queryKey:key,queryFn:loadBadge});
  const update=useMutation({mutationFn:(value:boolean)=>apiRequest('/me/preferences/show_unread',{method:'PUT',body:JSON.stringify({value:{enabled:value}})}),onSuccess:(_,v)=>client.setQueryData(key,v)});
  return <Panel className="workspace-panel"><h2>Unread notifications</h2><p>Keep the unread count beside the bell. Alerts remain available in Notifications.</p>
    {pref.isError?<button className="text-link" onClick={()=>void pref.refetch()}>Try again</button>:<label className="badge-choice"><input type="checkbox" disabled={pref.isLoading||update.isPending} checked={pref.data??true} onChange={e=>update.mutate(e.target.checked)}/> Show unread count</label>}
    {update.isError&&<p role="alert">Couldn’t save your preference. Try again.</p>}</Panel>;
}
function AdminProvisioningQueue({ requests, loading, error, busy, onReview }: { requests: SiteProvisioningRequest[]; loading: boolean; error: boolean; busy: boolean; onReview: (id: string, approve: boolean) => void }) {
  return <Panel className="workspace-panel settings-workspace"><div className="panel-heading"><div><h2>Industrial site provisioning</h2><p>Approving creates one site and grants the requester site-scoped ownership.</p></div><ShieldCheck size={19} /></div>{loading ? <Skeleton className="skeleton--row" /> : error ? <p className="inline-error">Provisioning requests could not be loaded.</p> : requests.length ? <div className="request-list">{requests.map((request) => <article className="request-row" key={request.id}><div><strong>{request.site_name}</strong><span>{request.requester_display_name || request.requester_email || 'Requester'} · {request.timezone_name}</span><small>{request.connection_mode} · {request.status} · {formatDateTime(request.requested_at)}</small></div>{request.status === 'pending' && <div><Button size="small" onClick={() => onReview(request.id, true)} disabled={busy}>Approve</Button><Button size="small" variant="quiet" onClick={() => onReview(request.id, false)} disabled={busy}>Reject</Button></div>}</article>)}</div> : <EmptyState icon={Factory} title="No pending requests" description="New industrial site requests will appear here for review." />}</Panel>;
}
