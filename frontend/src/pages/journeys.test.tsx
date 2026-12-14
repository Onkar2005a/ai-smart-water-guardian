import {render, screen} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {MemoryRouter,Route,Routes} from 'react-router-dom';
import {vi,test,expect,beforeEach} from 'vitest';
import {useAuthStore} from '../state/auth-store';
import {waterGuardianApi as api} from '../api/water-guardian';
import {MonitoringPage,PredictionsPage,ReportsPage} from './workspace-pages';
import TechnicalPage from './technical-page';
import type {ReadingBatch} from '../types';

vi.mock('../components/toast-provider',()=>({useToast:()=>({pushToast:vi.fn()})}));
vi.mock('../hooks/use-site-realtime',()=>({useSiteRealtime:()=> 'live'}));
vi.mock('../api/water-guardian',()=>({waterGuardianApi:{
  sites:vi.fn(),summary:vi.fn(),readings:vi.fn(),devices:vi.fn(),cycles:vi.fn(),filterMaintenance:vi.fn(),
  alerts:vi.fn(),models:vi.fn(),adminProvisioningRequests:vi.fn(),readingStatistics:vi.fn()
}}));
beforeEach(()=>{
  vi.clearAllMocks();
  useAuthStore.setState({user:null});
  vi.mocked(api.sites).mockResolvedValue([{id:'s',name:'Review',site_type:'domestic',timezone_name:'UTC',is_active:true}]);
  vi.mocked(api.summary).mockResolvedValue({site_id:'s',generated_at:new Date().toISOString(),latest_observed_at:null,readings:[],open_alert_count:0,online_device_count:0,total_device_count:0,note:''});
  vi.mocked(api.readings).mockResolvedValue({items:[],next_cursor:null});
  for(const fn of [api.devices,api.cycles,api.filterMaintenance,api.alerts,api.readingStatistics,api.adminProvisioningRequests])vi.mocked(fn).mockResolvedValue([]);
});
function view(Page:()=>React.ReactNode){
  const client=new QueryClient({defaultOptions:{queries:{retry:false}}});
  render(<MemoryRouter><QueryClientProvider client={client}><Routes>
    <Route path="/" element={<Page/>}/><Route path="/overview" element={<p>Back home</p>}/>
  </Routes></QueryClientProvider></MemoryRouter>);
}
test('customer insights never request model research',async()=>{
  view(PredictionsPage);
  expect(await screen.findByText('Forecasts are unavailable')).toBeVisible();
  expect(await screen.findByText('Recommended next step')).toBeVisible();
  expect(api.models).not.toHaveBeenCalled();
});
test('a site owner cannot enter administration',async()=>{
  useAuthStore.setState({user:{global_roles:[],site_roles:[{role_code:'owner',site_id:'s'}]} as unknown as NonNullable<ReturnType<typeof useAuthStore.getState>['user']>});
  view(TechnicalPage);
  expect(await screen.findByText('Back home')).toBeVisible();
  expect(api.adminProvisioningRequests).not.toHaveBeenCalled();
});
test('only hardware rows from the current site reach the chart or detail table',async()=>{
  vi.mocked(api.readings).mockResolvedValue({items:[
    {id:'a',source_kind:'simulated',site_id:'s',readings:[]},
    {id:'b',source_kind:'hardware',site_id:'other',readings:[]}
  ] as unknown as ReadingBatch[],next_cursor:null});
  view(MonitoringPage);
  expect(await screen.findByText('No readings to plot')).toBeVisible();
  await userEvent.selectOptions(screen.getByRole('combobox',{name:'Measurement'}),'tds');
  expect(api.readings).toHaveBeenCalledWith('s',expect.objectContaining({source_kind:'hardware',sensor_code:'tds'}));
  await userEvent.click(screen.getByText('Sensor details and sample quality'));
  expect(await screen.findByText('No observations in this period')).toBeVisible();
});
test('empty history disables export and supports all event categories',async()=>{
  view(ReportsPage);
  expect(await screen.findByRole('button',{name:'Export CSV'})).toBeDisabled();
  for(const category of ['Treatment','Maintenance','Alerts']){
    await userEvent.click(screen.getByRole('button',{name:category}));
    expect(await screen.findByText('No records found in this period.')).toBeVisible();
  }
});
