import {act,render} from '@testing-library/react';
import {useQueryClient,type QueryClient} from '@tanstack/react-query';
import {expect, test, vi} from 'vitest';
import {useEffect} from 'react';
import {AppProviders} from './app-providers';
import {useAuthStore} from '../state/auth-store';
import {useSiteStore} from '../state/site-store';
import type {CurrentUser} from '../types';

vi.mock('../api/client',async importOriginal=>({
  ...await importOriginal<typeof import('../api/client')>(),
  logoutRequest:vi.fn().mockResolvedValue(undefined)
}));

test('sign-out discards cached site names, research data and the selected site',async()=>{
  const admin={id:'one',global_roles:['admin']} as CurrentUser;
  const initial=useAuthStore.getState();
  const clients:QueryClient[]=[];
  function Observe(){
    const client=useQueryClient();
    useEffect(()=>{clients.push(client)},[client]);
    return null;
  }
  useAuthStore.setState({user:admin,initialize:async()=>undefined});
  const view=render(<AppProviders><Observe/></AppProviders>);
  try{
    const before=clients[0];
    useSiteStore.getState().selectSite('previous');
    before.setQueryData(['sites'],['Private site']);
    before.setQueryData(['model-catalog','previous'],{items:['private']});
    await act(async()=>useAuthStore.getState().signOut());
    act(()=>useAuthStore.setState({user:{...admin,id:'two',global_roles:[]}}));
    expect(useSiteStore.getState().selectedSiteId).toBeNull();
    expect(before.getQueryCache().getAll()).toHaveLength(0);
    expect(clients.at(-1)).not.toBe(before);
    expect(clients.at(-1)?.getQueryData(['sites'])).toBeUndefined();
  }finally{
    view.unmount();
    useAuthStore.setState(initial);
  }
});
