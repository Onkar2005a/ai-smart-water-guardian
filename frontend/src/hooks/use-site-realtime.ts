import { useEffect, useState } from 'react';
import { API_BASE_URL } from '../api/client';
import { useQueryClient } from '@tanstack/react-query';

export type RealtimeState = 'offline' | 'connecting' | 'live' | 'reconnecting';

const apiOrigin = new URL(API_BASE_URL, window.location.origin).origin;
const websocketBase = (import.meta.env.VITE_WS_BASE_URL?.trim() || apiOrigin.replace(/^http/, 'ws')).replace(/\/$/, '');

export function useSiteRealtime(siteId: string | null): RealtimeState {
  const queryClient = useQueryClient();
  const [state, setState] = useState<RealtimeState>('offline');

  useEffect(() => {
    if (!siteId) {
      setState('offline');
      return;
    }

    let stopped = false;
    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let delay = 1000;

    const connect = () => {
      if (stopped) return;
      setState(delay === 1000 ? 'connecting' : 'reconnecting');
      socket = new WebSocket(`${websocketBase}/ws/v1/sites/${encodeURIComponent(siteId)}`);
      socket.onopen = () => {
        delay = 1000;
        setState('live');
      };
      socket.onmessage = (message) => {
        let event: { event?: string };
        try {
          event = JSON.parse(String(message.data)) as { event?: string };
        } catch {
          return;
        }
        const common = [
          ['summary', siteId],
          ['readings', siteId],
          ['devices', siteId],
          ['devices-online', siteId],
          ['alerts', siteId],
          ['notifications', siteId],
          ['cycles', siteId],
          ['filters', siteId],
        ];
        if (event.event === 'reading.created') {
          void queryClient.invalidateQueries({ queryKey: ['summary', siteId] });
          void queryClient.invalidateQueries({ queryKey: ['readings', siteId] });
        } else if (event.event === 'device.connectivity') {
          void queryClient.invalidateQueries({ queryKey: ['summary', siteId] });
          void queryClient.invalidateQueries({ queryKey: ['devices', siteId] });
          void queryClient.invalidateQueries({ queryKey: ['devices-online', siteId] });
        } else if (event.event?.startsWith('alert.')) {
          void queryClient.invalidateQueries({ queryKey: ['alerts', siteId] });
          void queryClient.invalidateQueries({ queryKey: ['notifications', siteId] });
          void queryClient.invalidateQueries({ queryKey: ['summary', siteId] });
        } else if (event.event === 'purification.status') {
          void queryClient.invalidateQueries({ queryKey: ['cycles', siteId] });
        } else if (event.event === 'snapshot') {
          for (const key of common) void queryClient.invalidateQueries({ queryKey: key });
        }
      };
      socket.onerror = () => socket?.close();
      socket.onclose = () => {
        if (stopped) return;
        setState('reconnecting');
        retryTimer = window.setTimeout(() => {
          delay = Math.min(delay * 2, 30_000);
          connect();
        }, delay);
      };
    };

    connect();
    return () => {
      stopped = true;
      if (retryTimer !== undefined) window.clearTimeout(retryTimer);
      socket?.close();
    };
  }, [siteId, queryClient]);

  return state;
}
