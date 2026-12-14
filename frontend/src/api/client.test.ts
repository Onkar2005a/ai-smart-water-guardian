import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiRequest, loginRequest, restoreSession, setAccessToken } from './client';

describe('API client session handling', () => {
  afterEach(() => setAccessToken(null));

  it('refreshes an expired access token and retries once with the replacement in memory', async () => {
    document.cookie = 'aiwg_csrf=csrf-test; path=/';
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response('', { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ access_token: 'rotated-access' }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
      .mockResolvedValueOnce(new Response(JSON.stringify([{ id: 'site-1' }]), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    vi.stubGlobal('fetch', fetchMock);

    const result = await apiRequest<Array<{ id: string }>>('/sites');

    expect(result).toEqual([{ id: 'site-1' }]);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[1]?.[1]).toMatchObject({ method: 'POST', headers: { 'X-CSRF-Token': 'csrf-test' } });
    expect((fetchMock.mock.calls[2]?.[1] as RequestInit).headers).toBeInstanceOf(Headers);
    expect(((fetchMock.mock.calls[2]?.[1] as RequestInit).headers as Headers).get('Authorization')).toBe('Bearer rotated-access');
    expect(localStorage.length).toBe(0);
  });

  it('explains a throttled restoration without retrying indefinitely',async()=>{
    document.cookie = 'aiwg_csrf=test; path=/';
    const fetchMock=vi.fn().mockResolvedValue(new Response('',{status:429}));
    vi.stubGlobal('fetch',fetchMock);
    await expect(restoreSession()).rejects.toMatchObject({status:429,code:'refresh_limit'});
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('keeps the login access token in memory and uses it for the next API request', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ access_token: 'short-lived-token' }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ id: 'user-1' }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    vi.stubGlobal('fetch', fetchMock);

    await loginRequest('person@example.test', 'long-secret-password');
    await apiRequest('/auth/me', {}, { retryAuth: false });

    expect((fetchMock.mock.calls[0]?.[1] as RequestInit).credentials).toBe('include');
    const sentHeaders = (fetchMock.mock.calls[1]?.[1] as RequestInit).headers as Headers;
    expect(sentHeaders.get('Authorization')).toBe('Bearer short-lived-token');
    expect(localStorage.length).toBe(0);
  });
});
