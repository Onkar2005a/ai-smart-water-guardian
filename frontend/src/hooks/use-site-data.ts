import { useQuery } from '@tanstack/react-query';
import { waterGuardianApi } from '../api/water-guardian';
import { useSiteStore } from '../state/site-store';
import type { SensorCode, Site } from '../types';

export function useSites() {
  return useQuery({ queryKey: ['sites'], queryFn: waterGuardianApi.sites, staleTime: 30_000 });
}

export function useActiveSite(): { site: Site | null; siteId: string | null; sitesLoading: boolean; sitesError: boolean } {
  const selectedSiteId = useSiteStore((state) => state.selectedSiteId);
  const sites = useSites();
  const site = sites.data?.find((candidate) => candidate.id === selectedSiteId) || sites.data?.[0] || null;
  return { site, siteId: site?.id || null, sitesLoading: sites.isLoading, sitesError: sites.isError };
}

export function useSiteSummary(siteId: string | null, refetchInterval?: number) {
  return useQuery({
    queryKey: ['summary', siteId],
    queryFn: () => waterGuardianApi.summary(siteId || ''),
    enabled: Boolean(siteId),
    refetchInterval,
  });
}

export function useSiteReadings(siteId: string | null, start: string, end: string, options: { sensor_code?: SensorCode; device_id?: string } = {}) {
  return useQuery({
    queryKey: ['readings', siteId, start, end, options.sensor_code || '', options.device_id || ''],
    queryFn: () => waterGuardianApi.readings(siteId || '', { start, end, limit: 500, ...options }),
    enabled: Boolean(siteId),
    staleTime: 15_000,
  });
}
