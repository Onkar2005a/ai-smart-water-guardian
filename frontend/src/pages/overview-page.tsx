import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { motion, useReducedMotion } from 'framer-motion';
import { ArrowRight, Beaker, Bell, ChevronRight, Droplet, Factory, Filter, Gauge, Radio, Thermometer, Waves, WifiOff } from 'lucide-react';
import { ApiError } from '../api/client';
import { waterGuardianApi as api } from '../api/water-guardian';
import { useActiveSite, useSiteSummary } from '../hooks/use-site-data';
import { useSiteRealtime } from '../hooks/use-site-realtime';
import { useAuthStore } from '../state/auth-store';
import type { DashboardSummary, ParameterAssessment, ReadingBatch, SensorCode, WaterReading } from '../types';
import { Button, Dialog, EmptyState, Panel, Skeleton } from '../components/ui/primitives';

const metrics: [SensorCode, string, string, string, typeof Droplet][] = [
  ['ph', 'pH', 'Acidity or alkalinity', 'pH', Droplet],
  ['tds', 'TDS', 'Dissolved solids', 'mg/L', Beaker],
  ['turbidity', 'Turbidity', 'Water clarity', 'NTU', Waves],
  ['temperature', 'Temperature', 'Water temperature', '°C', Thermometer],
  ['water_level', 'Water level', 'Depth of water', 'm', Gauge],
];

function time(value?: string | null) {
  return value ? new Date(value).toLocaleString(undefined, {dateStyle:'medium', timeStyle:'short'}) : 'No readings yet';
}

function measure(rows: WaterReading[], code: SensorCode) {
  const matches = rows.filter(row=>row.sensor_code === code);
  if (matches.length > 1) return 'Multiple sensors';
  const row = matches[0];
  if (!row) return '—';
  const flags = {missing:'Missing', invalid:'Invalid', uncalibrated:'Calibration needed', out_of_range:'Out of range', sensor_error:'Sensor fault'};
  if (row.quality_status !== 'valid') return flags[row.quality_status];
  return row.normalized_value == null ? 'Missing' : Number(row.normalized_value).toLocaleString(undefined,{maximumFractionDigits:3});
}

export function homeStatus(summary: DashboardSummary, batch: ReadingBatch | undefined, assessment?: ParameterAssessment) {
  const offline = summary.total_device_count > 0 && !summary.online_device_count;
  if (summary.open_alert_count) return ['Attention required', 'Review open alerts for this site before relying on the latest readings.', '/alerts', 'Review alerts'];
  if (!summary.total_device_count) return ['Waiting for your first reading', 'Connect a water monitor to see your readings and follow changes over time.', '', 'View setup guide'];
  if (offline) return ['Device disconnected', 'Check the power and network connection. New readings will appear when your monitor reconnects.', '/devices', 'Check devices'];
  if (!batch || batch.source_kind !== 'hardware') return ['Waiting for measurements', 'Your monitor is online. Check its sensors if readings do not appear.', '/devices', 'Check sensors'];
  const age = Date.now() - Date.parse(batch.observed_at);
  if (!Number.isFinite(age) || age < 0 || age > 86400000) return ['Readings need updating', 'The last sample is out of date or has an unexpected time. Check your monitor before using it.', '/devices', 'Check devices'];
  if (assessment?.source_kind === 'hardware' && assessment.status === 'abnormal_measured_parameters')
    return ['Attention required', 'At least one measurement falls outside the reference range. Check the reading and arrange a repeat measurement.', '/monitoring', 'Review readings'];
  if (batch.readings.some(row=>row.quality_status !== 'valid') || metrics.some(([code])=>batch.readings.filter(r=>r.sensor_code===code&&r.normalized_value!==null).length!==1))
    return ['Check your sensors', 'Some readings are missing or need review. Check the affected sensors before using these values.', '/devices', 'Review sensors'];
  return ['Monitoring active', assessment?.status==='acceptable_measured_parameters' && assessment.source_kind==='hardware' ? 'The latest pH, dissolved solids and clarity readings are within the configured limits.' : 'Your monitor is sending readings. Review the latest sample and its history.', '/monitoring', 'View water quality'];
}

export function OverviewPage() {
  const { site, siteId, sitesLoading, sitesError } = useActiveSite();
  const cache = useQueryClient();
  const user = useAuthStore(s=>s.user);
  const [guide,setGuide] = useState(false);
  const reduced = useReducedMotion();
  const industrial = site?.site_type === 'industrial';
  const manage = user?.global_roles.includes('admin') || user?.site_roles.some(r=>r.site_id===siteId && r.role_code!=='viewer');
  const realtime = useSiteRealtime(siteId);
  const summary = useSiteSummary(siteId,60000);
  const requests = useQuery({queryKey:['my-provisioning-requests'],queryFn:api.myProvisioningRequests,enabled:!siteId&&!sitesLoading&&!sitesError});
  const latest = useQuery({queryKey:['readings',siteId,'home',summary.data?.latest_observed_at],queryFn:()=>api.readings(siteId!,{limit:1,source_kind:'hardware'}),enabled:!!siteId&&!!summary.data?.latest_observed_at});
  const batch = latest.isError ? undefined : latest.data?.items.find(row=>row.site_id===siteId && row.source_kind==='hardware');
  const assessment = useQuery({queryKey:['assessment',siteId,batch?.id],queryFn:()=>api.assessment(siteId!,batch!.id),enabled:!!batch});
  const cycles = useQuery({queryKey:['cycles',siteId],queryFn:()=>api.cycles(siteId!),enabled:!!siteId});
  const filters = useQuery({queryKey:['filters',siteId],queryFn:()=>api.filters(siteId!),enabled:!!siteId});
  const data = summary.data;
  if (sitesLoading || summary.isLoading || requests.isLoading) return <div role="status" aria-label="Loading home"><Skeleton className="skeleton--wide"/></div>;
  if (sitesError || summary.isError || requests.isError) {
    const denied = summary.error instanceof ApiError && [403,404].includes(summary.error.status);
    const retry = () => {
      if (sitesError || denied) void cache.invalidateQueries({queryKey:['sites']});
      if (summary.isError) void summary.refetch();
      if (requests.isError) void requests.refetch();
    };
    return <Panel><EmptyState icon={WifiOff} title={denied?'Site access unavailable':'We couldn’t load your site'}
      description={denied?'Select another site or ask the site owner to check your access.':'Check your connection and try again.'}
      action={<Button onClick={retry}>Try again</Button>}/></Panel>;
  }
  if (!site || !data) {
    const pending=requests.data?.find(r=>r.status==='pending');
    return <Panel><EmptyState icon={Factory} title={pending?'Your site is under review':'Choose a site to get started'} description={pending?`An administrator is reviewing ${pending.site_name}. It will appear here after approval.`:'Set up a home or request access to an industrial site.'} action={<Link className="text-link" to={pending?'/settings':'/welcome'}>{pending?'View settings':'Open site setup'} <ArrowRight size={16}/></Link>}/></Panel>;
  }
  const [title,description,path,action] = latest.isError && data.online_device_count && !data.open_alert_count
    ? ['Readings unavailable','We could not retrieve the latest sample. Try again below or check Water Quality.','/monitoring','Open Water Quality']
    : homeStatus(data,batch,assessment.isError ? undefined : assessment.data);
  const empty = data.total_device_count===0;
  const cycle = cycles.data?.[0];
  const service = filters.data?.filter(f=>f.last_maintenance_at).sort((a,b)=>Date.parse(b.last_maintenance_at!)-Date.parse(a.last_maintenance_at!))[0];
  const stale = batch && Date.now()-Date.parse(batch.observed_at)>86400000;
  const statusRows = [
    {icon:Radio,label:industrial?'Device coverage':'Water monitor',value:empty?(industrial?'No devices added':'No device added'):`${data.online_device_count} of ${data.total_device_count} online`,to:'/devices'},
    {icon:Waves,label:'Purification',value:cycles.isError?'History unavailable':cycles.isLoading?'Checking…':cycle?`Last record · ${cycle.status}`:empty?'Not connected':'No activity recorded',to:'/purification'},
    {icon:Filter,label:'Filter service',value:filters.isError?'History unavailable':filters.isLoading?'Checking…':service?time(service.last_maintenance_at):'No service yet',to:'/purification'},
    ...(industrial?[{icon:Bell,label:'Open alerts',value:String(data.open_alert_count),to:'/alerts'}]:[]),
  ];
  return <div className="customer-home">
    {realtime==='reconnecting' && <p role="status">Reconnecting to live updates. Displayed readings may be delayed.</p>}
    <section className="home-water" aria-labelledby="home-title">
      <div className="home-photo" aria-hidden="true"/>
      <div className="home-message">
        <h1 id="home-title">{empty&&!path ? industrial?<>Set up <em>site monitoring</em></>:<>Waiting for your <em>first reading</em></> : title}</h1>
        <p>{empty&&!path&&industrial?'No monitors are registered at this site. Review the setup steps with your site operator.':description}</p>
        {path?<Link className="home-cta" to={path}>{action}<ArrowRight size={17}/></Link>:<button className="home-cta" onClick={()=>setGuide(true)}>{action}<ArrowRight size={17}/></button>}
      </div>
    </section>
    <section className="home-system" aria-label="System status">
      {statusRows.map(({icon:Icon,label,value,to})=><Link key={label} to={to}><Icon size={23} strokeWidth={1.6}/><span>{label}<strong>{value}</strong></span><ChevronRight size={16}/></Link>)}
    </section>
    <div className="home-detail">
      <section className="home-measurements">
        <div className="home-heading"><h2>{industrial?'Latest site sample':'Water quality'}</h2><Link to="/monitoring">View details <ArrowRight size={15}/></Link></div>
        {latest.isError ? <button className="text-link" onClick={()=>void latest.refetch()}>Readings unavailable. Try again</button> :
          <p>{latest.isFetching&&!batch?'Loading readings…':batch?`${stale?'Last known sample':'Last updated'} · ${time(batch.observed_at)}`:'Measurements will appear here after the first update.'}</p>}
        <dl>{metrics.map(([code,label,help,unit,Icon])=>{
          const value=measure(batch?.readings??[],code);
          return <div key={code}><dt><Icon size={20} strokeWidth={1.7}/><span>{label}<small>{help}</small></span></dt>
            <dd><motion.strong key={value} initial={reduced?false:{opacity:0.5}} animate={{opacity:1}}>{value}</motion.strong> <small>{unit}</small></dd></div>;
        })}</dl>
      </section>
      <section className="home-care">
        <h2>{industrial?'Site operations':'Purification & care'}</h2>
        <p>{industrial?site.name:'Your system at a glance'}</p>
        <div className="care-row"><h3>{industrial?'Operating requirements':'Treatment activity'}</h3>
          <p>{industrial?'Review the monitoring points and limits for your process with the site operator before commissioning devices.':cycles.isError?'Treatment records could not be loaded.':cycle?`Last recorded ${time(cycle.started_at)}. Live equipment status is unavailable.`:'Live treatment status is unavailable. You can review recorded treatment cycles in Purification.'}</p>
          <Link to={industrial?'/devices':'/purification'}>{industrial?'Review devices':'View purification'} <ArrowRight size={15}/></Link>
        </div>
        <div className="care-row"><h3>{industrial?'Service history':'Filter maintenance'}</h3>
          <p>{filters.isError?'Service records could not be loaded.':filters.isLoading?'Checking service history…':service?`${service.filter_type} · ${service.device_name} · ${service.last_maintenance_action}`:filters.data?.length?`${filters.data.length} filters recorded. Check service records for each device.`:'Once a filter is installed, record its service visits to keep track of maintenance.'}</p>
          <Link to="/purification">Review maintenance <ArrowRight size={15}/></Link>
        </div>
      </section>
    </div>
    <Dialog open={guide} title="Getting your monitor ready" onClose={()=>setGuide(false)} actions={<Link className="home-cta" to="/devices" onClick={()=>setGuide(false)}>Open My Devices <ArrowRight size={16}/></Link>}>
      <p>Connecting requires a compatible physical monitor. You can review the steps now.</p>
      <ol className="guide-list"><li>{manage?'Register the monitor in My Devices when you have it.':'Ask a site operator to register the monitor.'}</li><li>Have the installer configure the sensors and verify calibration.</li><li>Check for the first update on Home before relying on readings.</li></ol>
    </Dialog>
  </div>;
}
