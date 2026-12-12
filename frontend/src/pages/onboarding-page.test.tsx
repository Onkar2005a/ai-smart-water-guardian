import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { OnboardingPage } from './onboarding-page';
import { useAuthStore } from '../state/auth-store';
import { ToastProvider } from '../components/toast-provider';
import type { CurrentUser } from '../types';

const newUser: CurrentUser = {
  id: 'a-user-id',
  email: 'person@example.test',
  display_name: 'Avery Rivers',
  is_active: true,
  global_roles: [],
  site_ids: [],
  site_roles: [],
  created_at: '2026-01-01T00:00:00Z',
};

describe('first-login onboarding', () => {
  beforeEach(() => {
    useAuthStore.setState({ status: 'authenticated', user: newUser, onboarding: null });
  });

  it('submits a site-scoped industrial request and saves the onboarding preference', async () => {
    const user = userEvent.setup();
    const requestResponse = {
      id: 'request-1', requester_user_id: newUser.id, requester_email: newUser.email, requester_display_name: newUser.display_name,
      site_type: 'industrial', site_name: 'North works', timezone_name: 'Asia/Kolkata', connection_mode: 'simulation',
      status: 'pending', requested_at: '2026-01-01T00:00:00Z', reviewed_at: null, reviewed_by_user_id: null,
      review_note: null, approved_site_id: null,
    };
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const path = new URL(String(input)).pathname;
      const data = path.endsWith('/sites/provisioning-requests') ? requestResponse : newUser;
      return new Response(JSON.stringify(data), { status: path.endsWith('/sites/provisioning-requests') ? 201 : 200, headers: { 'Content-Type': 'application/json' } });
    });
    vi.stubGlobal('fetch', fetchMock);
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={queryClient}><ToastProvider><MemoryRouter><OnboardingPage /></MemoryRouter></ToastProvider></QueryClientProvider>);

    await user.click(screen.getByRole('button', { name: /industrial/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.type(await screen.findByRole('textbox', { name: /site name/i }), 'North works');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(await screen.findByRole('button', { name: /explore in simulation mode/i }));
    await user.click(screen.getByRole('button', { name: /request site approval/i }));

    expect(fetchMock).toHaveBeenCalledTimes(2);
    const requestCall = fetchMock.mock.calls.find(([input]) => new URL(String(input)).pathname.endsWith('/sites/provisioning-requests'));
    const body = JSON.parse(String(requestCall?.[1]?.body));
    expect(body).toMatchObject({ name: 'North works', timezone_name: expect.any(String), connection_mode: 'simulation' });
    expect(useAuthStore.getState().onboarding).toMatchObject({
      schema_version: 1,
      completed: true,
      usage_type: 'industrial',
      connection_mode: 'simulation',
      site_draft: { name: 'North works' },
      provisioning_status: 'pending',
    });
    expect(useAuthStore.getState().user?.global_roles).toEqual([]);
    expect(useAuthStore.getState().user?.site_ids).toEqual([]);
    expect(screen.getByText(/no sample sensor history is generated automatically/i)).toBeInTheDocument();
  });
});
