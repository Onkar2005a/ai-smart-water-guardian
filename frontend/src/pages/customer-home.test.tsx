import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';
import { AppShell } from '../components/app-shell';
import { OverviewPage, homeStatus } from './overview-page';
import { waterGuardianApi as api } from '../api/water-guardian';
import type { DashboardSummary, ReadingBatch, Site } from '../types';

vi.mock('../hooks/use-site-realtime',()=>({useSiteRealtime:()=> 'live'}));
vi.mock('../components/toast-provider',()=>({useToast:()=>({pushToast:vi.fn()})}));
vi.mock('../state/auth-store',()=>({useAuthStore:(select:(s:unknown)=>unknown)=>select({
  user:{display_name:'Review',global_roles:[],site_roles:[{site_id:'home',role_code:'owner'},{site_id:'plant',role_code:'viewer'}]},
  refreshUser:async()=>undefined
})}));
vi.mock('../api/water-guardian',()=>({waterGuardianApi:{
  sites:vi.fn(),summary:vi.fn(),notifications:vi.fn(),cycles:vi.fn(),filters:vi.fn(),
  readings:vi.fn(),assessment:vi.fn(),predictions:vi.fn(),models:vi.fn(),myProvisioningRequests:vi.fn()
}}));
const empty:DashboardSummary={site_id:'home',generated_at:new Date().toISOString(),latest_observed_at:null,readings:[],open_alert_count:0,online_device_count:0,total_device_count:0,note:''};
const home:Site={id:'home',name:'Home site',site_type:'domestic',timezone_name:'UTC',is_active:true};
beforeEach(()=>{
  vi.clearAllMocks();
  vi.stubGlobal('matchMedia',()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()}));
  vi.mocked(api.sites).mockResolvedValue([home]);
  vi.mocked(api.summary).mockResolvedValue(empty);
  vi.mocked(api.notifications).mockResolvedValue([]);
  vi.mocked(api.cycles).mockResolvedValue([]);
  vi.mocked(api.filters).mockResolvedValue([]);
});
function view(){
  const client=new QueryClient({defaultOptions:{queries:{retry:false}}});
  render(<MemoryRouter initialEntries={['/overview']}><QueryClientProvider client={client}>
    <Routes><Route element={<AppShell/>}><Route path="/overview" element={<OverviewPage/>}/></Route></Routes>
  </QueryClientProvider></MemoryRouter>);
}
test('a connected socket cannot imply that equipment exists',async()=>{
  view();
  expect(await screen.findByText('No device added')).toBeVisible();
  expect(screen.getByText('Not connected')).toBeVisible();
  expect(screen.getByRole('button',{name:'View setup guide'})).toBeEnabled();
  expect(api.models).not.toHaveBeenCalled();
  expect(api.predictions).not.toHaveBeenCalled();
  expect(api.readings).not.toHaveBeenCalled();
  const nav=within(screen.getByRole('navigation',{name:'Main navigation'}));
  expect(nav.getAllByRole('link').map(a=>a.textContent)).toEqual(['Home','Water Quality','Purification','Smart Insights','My Devices','History']);
  await userEvent.click(screen.getByRole('button',{name:'Account menu'}));
  expect(screen.getByRole('link',{name:'Account settings'})).toHaveAttribute('href','/settings');
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByText('Account settings')).toBeNull();
});
test('industrial viewer gets site coverage and operator guidance',async()=>{
  vi.mocked(api.sites).mockResolvedValue([{...home,id:'plant',site_type:'industrial',name:'Test plant'}]);
  vi.mocked(api.summary).mockResolvedValue({...empty,site_id:'plant'});
  view();
  expect(await screen.findByText('Site operations')).toBeVisible();
  expect(screen.getByText('Device coverage')).toBeVisible();
  expect(screen.getByText('Ask a site operator to register the monitor.')).toBeInTheDocument();
  expect(screen.queryByText('Register the monitor in My Devices when you have it.')).toBeNull();
});
test('retry recovers the dashboard without another login',async()=>{
  vi.mocked(api.summary).mockRejectedValueOnce(new Error('offline'));
  view();
  await userEvent.click(await screen.findByRole('button',{name:'Try again'}));
  expect(await screen.findByText('No device added')).toBeVisible();
});
test('simulation cannot supply readings or trigger assessment on Home',async()=>{
  vi.mocked(api.summary).mockResolvedValue({...empty,online_device_count:1,total_device_count:1,latest_observed_at:empty.generated_at});
  vi.mocked(api.readings).mockResolvedValue({items:[{id:'sim',site_id:'home',source_kind:'simulated',readings:[]} as unknown as ReadingBatch],next_cursor:null});
  view();
  expect(await screen.findByText('Waiting for measurements')).toBeVisible();
  expect(api.assessment).not.toHaveBeenCalled();
});
test('disconnection and alerts take priority over historical observations',()=>{
  const disconnected={...empty,total_device_count:1};
  expect(homeStatus(disconnected,undefined)[0]).toBe('Device disconnected');
  expect(homeStatus({...disconnected,open_alert_count:1},undefined)[2]).toBe('/alerts');
});

test('mobile shortcuts open the full menu and Escape restores focus',async()=>{
  view();
  const more=await screen.findByText('More');
  // jsdom does not apply mobile media queries.
  more.parentElement!.style.display='flex';
  await userEvent.click(more);
  expect(more).toHaveAttribute('aria-expanded','true');
  await userEvent.keyboard('{Escape}');
  expect(more).toHaveAttribute('aria-expanded','false');
  await waitFor(()=>expect(more).toHaveFocus());
});

test('offline messaging clears when the browser reconnects', async () => {
  view();
  await screen.findByText('No device added');
  vi.stubGlobal('navigator',{onLine:false});
  try {
    window.dispatchEvent(new Event('offline'));
    expect(await screen.findByText(/you’re offline/i)).toBeVisible();
    vi.stubGlobal('navigator',{onLine:true});
    window.dispatchEvent(new Event('online'));
    await waitFor(()=>expect(screen.queryByText(/you’re offline/i)).toBeNull());
  } finally {
    vi.unstubAllGlobals();
  }
});
