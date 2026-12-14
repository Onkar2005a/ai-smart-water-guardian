import {useQuery} from '@tanstack/react-query';
import {Link} from 'react-router-dom';
import {waterGuardianApi as api} from '../api/water-guardian';
import {useActiveSite,useSiteSummary} from '../hooks/use-site-data';
import {useSiteRealtime} from '../hooks/use-site-realtime';
import {Panel,Skeleton} from '../components/ui/primitives';
import {homeStatus} from './overview-page';
import {formatDateTime} from './dashboard/ui';

export function Advice({compact=false}:{compact?:boolean}){
  const {siteId,site}=useActiveSite();
  useSiteRealtime(siteId);
  const summary=useSiteSummary(siteId,60000);
  const data=summary.data;
  const latest=useQuery({queryKey:['readings',siteId,'home',data?.latest_observed_at],
    queryFn:()=>api.readings(siteId!,{limit:1,source_kind:'hardware'}),enabled:!!siteId&&!!data?.latest_observed_at});
  const batch=latest.data?.items.find(row=>row.site_id===siteId && row.source_kind==='hardware');
  const assessment=useQuery({queryKey:['assessment',siteId,batch?.id],queryFn:()=>api.assessment(siteId!,batch!.id),enabled:!!batch});
  const queries=[summary,latest,assessment];
  const failed=queries.find(q=>q.isError);
  if(failed) return <Panel><p role="alert">We couldn’t check your readings.</p><button className="text-link" onClick={()=>void failed.refetch()}>Try again</button></Panel>;
  if(!data||queries.some(q=>q.isLoading))return <Skeleton className="skeleton--row"/>;
  const [title,copy,path,action]=homeStatus(data,batch,assessment.data);
  const unusual=assessment.data?.parameters.filter(x=>x.status==='abnormal_measured_parameter');
  return <Panel className="workspace-panel advice">
    <p className="eyebrow">Recommended next step</p>
    <h2>{title}</h2><p>{copy}</p>
    {!compact && batch && <p>Sample taken {formatDateTime(batch.observed_at)}. {site?.site_type==='industrial'?'Check your process requirements with the site operator.':assessment.data?.status==='insufficient_data'?'There isn’t enough information to assess this sample.':''}</p>}
    {!!unusual?.length && <p>Outside the reference range · {unusual.map(x=>x.sensor_code==='tds'?'TDS':x.sensor_code==='ph'?'pH':x.sensor_code).join(', ')}</p>}
    <Link className="text-link" to={path||'/devices'}>{path?action:'Set up a monitor'} →</Link>
  </Panel>;
}
