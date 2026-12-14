import { apiRequest } from './client';
import type {
  AlertRecord,
  DashboardSummary,
  TreatmentSessionRecord,
  TreatmentProfileRecord,
  ModelCatalog,
  ParameterAssessment,
  Device,
  DeviceProvisioned,
  DeviceSensor,
  FilterMaintenance,
  FilterAssembly,
  InferenceStatus,
  Membership,
  NotificationRecord,
  PredictionRecord,
  PurificationCycle,
  ReadingPage,
  ReadingStatistics,
  Site,
  SiteProvisioningRequest,
  SensorCode,
} from '../types';

const sitePath = (siteId: string) => `/sites/${encodeURIComponent(siteId)}`;
const query = (values: Record<string, string | number | boolean | undefined>) => {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value !== undefined && value !== '') params.set(key, String(value));
  const serialized = params.toString();
  return serialized ? `?${serialized}` : '';
};
const json = (method: string, body?: unknown): RequestInit => ({ method, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });

export const waterGuardianApi = {
  sites: () => apiRequest<Site[]>('/sites'),
  createDomesticSite: (body: { name: string; timezone_name: string; connection_mode: 'hardware' | 'simulation' }) =>
    apiRequest<Site>('/sites/domestic', json('POST', body)),
  requestIndustrialSite: (body: { name: string; timezone_name: string; connection_mode: 'hardware' | 'simulation' }) =>
    apiRequest<SiteProvisioningRequest>('/sites/provisioning-requests', json('POST', body)),
  myProvisioningRequests: () => apiRequest<SiteProvisioningRequest[]>('/sites/me/provisioning-requests'),
  adminProvisioningRequests: (state: 'pending' | 'approved' | 'rejected' | 'all' = 'pending') =>
    apiRequest<SiteProvisioningRequest[]>(`/sites/admin/provisioning-requests${query({ state, limit: 200 })}`),
  approveProvisioningRequest: (requestId: string, review_note?: string) =>
    apiRequest<SiteProvisioningRequest>(`/sites/admin/provisioning-requests/${encodeURIComponent(requestId)}/approve`, json('POST', { review_note })),
  rejectProvisioningRequest: (requestId: string, review_note?: string) =>
    apiRequest<SiteProvisioningRequest>(`/sites/admin/provisioning-requests/${encodeURIComponent(requestId)}/reject`, json('POST', { review_note })),
  createAdminSite: (body: { name: string; site_type: 'domestic' | 'industrial'; timezone_name: string; owner_email?: string }) =>
    apiRequest<Site>('/sites', json('POST', body)),
  memberships: (siteId: string) => apiRequest<Membership[]>(`${sitePath(siteId)}/memberships`),
  addMembership: (siteId: string, user_email: string, role_code: 'operator' | 'viewer') =>
    apiRequest<Membership>(`${sitePath(siteId)}/memberships`, json('POST', { user_email, role_code })),
  removeMembership: (siteId: string, userId: string) =>
    apiRequest<void>(`${sitePath(siteId)}/memberships/${encodeURIComponent(userId)}`, json('DELETE')),

  summary: (siteId: string) => apiRequest<DashboardSummary>(`${sitePath(siteId)}/summary?source_kind=hardware`),
  readings: (siteId: string, input: { start?: string; end?: string; sensor_code?: SensorCode; device_id?: string; limit?: number; cursor?: string; source_kind?: 'hardware' } = {}) =>
    apiRequest<ReadingPage>(`${sitePath(siteId)}/readings${query(input)}`),
  readingStatistics: (siteId: string, start: string, end: string) =>
    apiRequest<ReadingStatistics[]>(`${sitePath(siteId)}/reports/readings${query({ start, end, source_kind: 'hardware' })}`),
  devices: (siteId: string) => apiRequest<(Device & {device_kind?:string})[]>(`${sitePath(siteId)}/devices`).then(rows => rows.filter(d=>d.device_kind===undefined || d.device_kind==="hardware")),
  createDevice: (siteId: string, body: { display_name: string; firmware_version?: string }) =>
    apiRequest<DeviceProvisioned>(`${sitePath(siteId)}/devices`, json('POST', body)),
  updateDevice: (siteId: string, deviceId: string, body: { display_name?: string; enabled?: boolean }) =>
    apiRequest<Device>(`${sitePath(siteId)}/devices/${encodeURIComponent(deviceId)}`, json('PATCH', body)),
  rotateDeviceCredential: (siteId: string, deviceId: string) =>
    apiRequest<DeviceProvisioned>(`${sitePath(siteId)}/devices/${encodeURIComponent(deviceId)}/rotate-credential`, json('POST')),
  sensors: (siteId: string, deviceId: string) =>
    apiRequest<DeviceSensor[]>(`/devices/${encodeURIComponent(deviceId)}/sensors${query({ site_id: siteId })}`),
  addSensor: (siteId: string, deviceId: string, body: { sensor_code: SensorCode; sensor_slot: string; model?: string; serial_number?: string }) =>
    apiRequest<DeviceSensor>(`/devices/${encodeURIComponent(deviceId)}/sensors${query({ site_id: siteId })}`, json('POST', body)),
  calibrations: (siteId: string, deviceId: string, sensorId: string) =>
    apiRequest<unknown[]>(`/devices/${encodeURIComponent(deviceId)}/sensors/${encodeURIComponent(sensorId)}/calibrations${query({ site_id: siteId })}`),
  createCalibration: (siteId: string, deviceId: string, sensorId: string, body: Record<string, unknown>) =>
    apiRequest<unknown>(`/devices/${encodeURIComponent(deviceId)}/sensors/${encodeURIComponent(sensorId)}/calibrations${query({ site_id: siteId })}`, json('POST', body)),

  treatmentSessions: (siteId: string) => apiRequest<TreatmentSessionRecord[]>(`${sitePath(siteId)}/treatment-sessions`),
  treatmentProfiles: (siteId: string) => apiRequest<TreatmentProfileRecord[]>(`${sitePath(siteId)}/treatment-profiles`),
  createTreatmentSession: (siteId: string, body: { request_key: string; mode: 'observation' | 'simulation'; scenario?: string; input_batch_id?: string; profile_id?: string }) => apiRequest<TreatmentSessionRecord>(`${sitePath(siteId)}/treatment-sessions`, json('POST', body)),
  transitionTreatment: (siteId: string, sessionId: string, body: { request_key: string; expected_version: number; target: string; reason: string }) => apiRequest<TreatmentSessionRecord>(`${sitePath(siteId)}/treatment-sessions/${encodeURIComponent(sessionId)}/transitions`, json('POST', body)),
  models: (siteId: string) => apiRequest<ModelCatalog>(`${sitePath(siteId)}/models`),
  assessment: (siteId: string, batchId: string) => apiRequest<ParameterAssessment>(`${sitePath(siteId)}/assessments/${encodeURIComponent(batchId)}`),
  predictions: (siteId: string) => apiRequest<{ items: PredictionRecord[]; inference: InferenceStatus }>(`${sitePath(siteId)}/predictions`),
  inferenceStatus: (siteId: string) => apiRequest<InferenceStatus>(`${sitePath(siteId)}/predictions/status`),
  cycles: (siteId: string) => apiRequest<PurificationCycle[]>(`${sitePath(siteId)}/purification-cycles`),
  createCycle: (siteId: string, body: Record<string, unknown>) => apiRequest<PurificationCycle>(`${sitePath(siteId)}/purification-cycles`, json('POST', body)),
  filterMaintenance: (siteId: string) => apiRequest<FilterMaintenance[]>(`${sitePath(siteId)}/filter-maintenance`),
  filters: (siteId: string) => apiRequest<FilterAssembly[]>(`${sitePath(siteId)}/filters`),
  createFilterMaintenance: (siteId: string, body: Record<string, unknown>) => apiRequest<FilterMaintenance>(`${sitePath(siteId)}/filter-maintenance`, json('POST', body)),
  alerts: (siteId: string, state?: 'open' | 'acknowledged' | 'resolved') =>
    apiRequest<AlertRecord[]>(`${sitePath(siteId)}/alerts${query({ state, limit: 200, source_kind: 'hardware' })}`),
  acknowledgeAlert: (siteId: string, alertId: string) =>
    apiRequest<AlertRecord>(`${sitePath(siteId)}/alerts/${encodeURIComponent(alertId)}/acknowledge`, json('POST')),
  resolveAlert: (siteId: string, alertId: string) =>
    apiRequest<AlertRecord>(`${sitePath(siteId)}/alerts/${encodeURIComponent(alertId)}/resolve`, json('POST')),
  notifications: (siteId: string, unreadOnly = false) =>
    apiRequest<NotificationRecord[]>(`${sitePath(siteId)}/notifications${query({ unread_only: unreadOnly, source_kind: 'hardware' })}`),
  markNotificationRead: (notificationId: string) => apiRequest<void>(`/notifications/${encodeURIComponent(notificationId)}/read`, json('POST')),
};
