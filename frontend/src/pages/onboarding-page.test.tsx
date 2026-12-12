import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { OnboardingPage } from './onboarding-page';
import { useAuthStore } from '../state/auth-store';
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

  it('saves the selected workspace as a preference without granting roles or creating measurements', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ preference_key: 'onboarding', value: {} }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }));
    vi.stubGlobal('fetch', fetchMock);
    render(<MemoryRouter><OnboardingPage /></MemoryRouter>);

    await user.click(screen.getByRole('button', { name: /industrial/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.type(await screen.findByRole('textbox', { name: /site name/i }), 'North works');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(await screen.findByRole('button', { name: /explore in simulation mode/i }));
    await user.click(screen.getByRole('button', { name: /save and enter workspace/i }));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const request = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(JSON.parse(String(request.body))).toMatchObject({
      value: {
        schema_version: 1,
        completed: true,
        usage_type: 'industrial',
        connection_mode: 'simulation',
        site_draft: { name: 'North works' },
      },
    });
    expect(useAuthStore.getState().user?.global_roles).toEqual([]);
    expect(useAuthStore.getState().user?.site_ids).toEqual([]);
    expect(screen.getByText(/no sample readings are generated/i)).toBeInTheDocument();
  });
});
