import {lazy,Suspense,useState} from 'react';
import {Navigate, Link} from 'react-router-dom';
import {useQuery} from '@tanstack/react-query';
import {Settings2} from 'lucide-react';
import {useAuthStore} from '../state/auth-store';
import {useActiveSite} from '../hooks/use-site-data';
import {waterGuardianApi as api} from '../api/water-guardian';
import {LoadingPanel,PageHeading,formatDateTime,NoSitePanel} from './dashboard/ui';
import {Panel} from '../components/ui/primitives';
import {Provisioning} from './workspace-pages';

const Models=lazy(()=>import('./predictions-workspace').then(m=>({default:m.PredictionsWorkspace})));
const Lab=lazy(()=>import('./treatment-workspace').then(m=>({default:m.TreatmentWorkspace})));

export default function TechnicalPage(){
  const user=useAuthStore(s=>s.user);
  const [tab,setTab]=useState('Site approvals');
  if(!user?.global_roles.includes('admin'))return <Navigate to="/overview" replace/>;
  return <div className="workspace-page">
    <PageHeading eyebrow="Restricted workspace" icon={Settings2} title="Administration" description="Review site requests and research evidence. Physical controls remain locked."/>
    <div className="switches" role="group" aria-label="Administration">
    {['Site approvals','Model research','Treatment lab','Diagnostics & audit'].map(name=><button key={name} aria-pressed={tab===name} onClick={()=>setTab(name)}>{name}</button>)}</div>
    <Suspense fallback={<LoadingPanel/>}>{tab==='Site approvals'?<Provisioning/>:tab==='Model research'?<Models/>:tab==='Treatment lab'?<Lab history={<Link to="/purification" className="text-link">Review treatment records in Purification →</Link>}/>:<Diagnostics/>}</Suspense>
  </div>;
}
function Diagnostics(){
  const {siteId}=useActiveSite();
  const devices=useQuery({queryKey:['devices',siteId],queryFn:()=>api.devices(siteId!),enabled:!!siteId});
  const audit=useQuery({queryKey:['treatment-sessions',siteId],queryFn:()=>api.treatmentSessions(siteId!),enabled:!!siteId});
  if(!siteId)return <NoSitePanel/>;
  if(devices.isError||audit.isError)return <p role="alert">Diagnostics unavailable. Check your access and connection.</p>;
  if(devices.isPending||audit.isPending)return <LoadingPanel/>;
  return <><Panel className="workspace-panel"><h2>Device diagnostics</h2>
  {devices.data.length?devices.data.map(d=><p key={d.id}>{d.display_name} · {d.status} · Firmware {d.firmware_version||'unknown'} · Last contact {d.last_seen_at?formatDateTime(d.last_seen_at):'never'}</p>):<p>No hardware registered.</p>}</Panel>
  <Panel className="workspace-panel"><h2>Treatment audit</h2><p>Transitions from the latest 50 decision sessions. Simulation results are separate from physical records.</p>
  {audit.data.length?audit.data.map(s=><details key={s.id}><summary>{s.mode} · {formatDateTime(s.created_at)} · {s.state}</summary>
    {s.transitions.map(t=><p key={t.sequence}>{formatDateTime(t.occurred_at)} · {t.from_state||'New'} → {t.to_state} · {t.reason} · {t.actor_user_id||'System'}</p>)}</details>):<p>No treatment decisions recorded.</p>}</Panel></>;
}
