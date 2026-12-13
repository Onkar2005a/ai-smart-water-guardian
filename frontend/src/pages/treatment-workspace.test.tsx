import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';
import { TreatmentWorkspace } from './treatment-workspace';
import { waterGuardianApi } from '../api/water-guardian';
vi.mock('../hooks/use-site-data',()=>({useActiveSite:()=>({siteId:'fixture-site',site:{site_type:'domestic'}})}));
vi.mock('../state/auth-store',()=>({useAuthStore:(selector:(s:unknown)=>unknown)=>selector({user:{id:'fixture-user',global_roles:[],site_roles:[{site_id:'fixture-site',role_code:'owner'}]}})}));
vi.mock('../api/water-guardian',()=>({waterGuardianApi:{treatmentSessions:vi.fn(),treatmentProfiles:vi.fn(),readings:vi.fn(),createTreatmentSession:vi.fn(),transitionTreatment:vi.fn()}}));
function view(){return render(<MemoryRouter><QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}><TreatmentWorkspace/></QueryClientProvider></MemoryRouter>);}
beforeEach(()=>{vi.clearAllMocks();vi.mocked(waterGuardianApi.treatmentSessions).mockResolvedValue([]);vi.mocked(waterGuardianApi.treatmentProfiles).mockResolvedValue([]);vi.mocked(waterGuardianApi.readings).mockResolvedValue({items:[],next_cursor:null});});
test('physical controls stay disabled and synthetic scenarios are explicitly labelled',async()=>{view();expect(await screen.findByText('No treatment decisions yet')).toBeInTheDocument();expect(screen.getByRole('button',{name:'Start physical treatment'})).toBeDisabled();expect(screen.getByRole('button',{name:'Operate equipment'})).toBeDisabled();expect(screen.getByLabelText('Simulation scenario').children).toHaveLength(8);expect(screen.getByText(/Synthetic inputs are stored only in simulation sessions/)).toBeInTheDocument();});
test('failed simulation creates an honest error without fabricated session outcomes',async()=>{vi.mocked(waterGuardianApi.createTreatmentSession).mockRejectedValue(new Error('explicit fixture error'));view();await userEvent.click(await screen.findByRole('button',{name:'Create simulation'}));expect(await screen.findByRole('alert')).toHaveTextContent('The request could not be completed');expect(screen.getByText('No treatment decisions yet')).toBeInTheDocument();});
test('session API errors preserve a visible error state',async()=>{vi.mocked(waterGuardianApi.treatmentSessions).mockRejectedValue(new Error('explicit fixture failure'));view();expect(await screen.findByText('Decision history unavailable')).toBeInTheDocument();});
