import {useReducedMotion} from 'framer-motion';
import {Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis} from 'recharts';
import {formatDateTime} from './dashboard/ui';

export type Point={at:number;value:number|null};
export default function HistoryChart({points,unit,label}:{points:Point[];unit:string;label:string}) {
  const reduced=useReducedMotion();
  return <div className="report-chart" role="img" aria-label={label+' trend in '+unit}>
    <ResponsiveContainer width="100%" height="100%"><AreaChart data={points} margin={{right:12,left:-10,top:12}}>
      <CartesianGrid stroke="var(--line)" vertical={false}/>
      <XAxis type="number" domain={['dataMin','dataMax']} dataKey="at" minTickGap={36} tickFormatter={v=>new Date(v).toLocaleString(undefined,{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'})}/>
      <YAxis width={68} domain={['auto','auto']}/>
      <Tooltip labelFormatter={v=>formatDateTime(new Date(Number(v)).toISOString())} contentStyle={{background:'var(--surface-raised)',borderColor:'var(--line)'}}/>
      <Area name={label} unit={' '+unit} type="linear" dataKey="value" dot={points.length<36} stroke="var(--teal)" fill="#55bdb1" fillOpacity={.18} isAnimationActive={!reduced}/>
    </AreaChart></ResponsiveContainer>
  </div>;
}
