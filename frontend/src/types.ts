export type SiteRole = { site_id: string; role_code: 'owner' | 'operator' | 'viewer' };

export type CurrentUser = {
  id: string;
  email: string;
  display_name: string;
  is_active: boolean;
  global_roles: string[];
  site_ids: string[];
  site_roles: SiteRole[];
  created_at: string;
};

export type Site = {
  id: string;
  name: string;
  site_type: 'domestic' | 'industrial';
  timezone_name: string;
  is_active: boolean;
};

export type SiteProvisioningRequest = {
  id: string;
  requester_user_id: string;
  requester_email: string | null;
  requester_display_name: string | null;
  site_type: 'industrial';
  site_name: string;
  timezone_name: string;
  connection_mode: 'hardware' | 'simulation';
  status: 'pending' | 'approved' | 'rejected';
  requested_at: string;
  reviewed_at: string | null;
  reviewed_by_user_id: string | null;
  review_note: string | null;
  approved_site_id: string | null;
};

export type OnboardingPreference = {
  schema_version: 1;
  completed: boolean;
  usage_type: 'domestic' | 'industrial';
  connection_mode: 'hardware' | 'simulation';
  site_draft: { name: string; timezone_name: string };
  completed_at: string;
  site_id?: string;
  provisioning_status?: 'pending' | 'approved' | 'rejected';
};

export type SensorCode = 'ph' | 'tds' | 'turbidity' | 'temperature' | 'water_level';
export type ReadingQuality = 'valid' | 'missing' | 'invalid' | 'out_of_range' | 'sensor_error' | 'uncalibrated';
export type SourceKind = 'hardware' | 'manual' | 'simulated' | 'imported';
export type Scalar = string | number | null;

export type SensorValue = {
  sensor_code: SensorCode;
  value: Scalar;
  unit: string;
  quality_status: ReadingQuality;
  observed_at: string;
  source_kind: SourceKind;
};

export type DashboardSummary = {
  site_id: string;
  generated_at: string;
  latest_observed_at: string | null;
  readings: SensorValue[];
  open_alert_count: number;
  online_device_count: number;
  total_device_count: number;
  note: string;
};

export type WaterReading = {
  id: string;
  reading_batch_id: string;
  device_sensor_id: string | null;
  sensor_catalog_id: string;
  observed_at: string;
  raw_value: Scalar;
  raw_unit: string | null;
  normalized_value: Scalar;
  normalized_unit: string | null;
  quality_status: ReadingQuality;
  sensor_code: SensorCode | null;
  sensor_slot: string | null;
};

export type ReadingBatch = {
  id: string;
  site_id: string;
  device_id: string | null;
  source_kind: SourceKind;
  observed_at: string;
  received_at: string;
  payload_schema_version: string;
  readings: WaterReading[];
};

export type ReadingPage = { items: ReadingBatch[]; next_cursor: string | null };
export type ReadingStatistics = {
  sensor_code: SensorCode;
  unit: string;
  count: number;
  minimum: Scalar;
  maximum: Scalar;
  mean: Scalar;
};

export type Device = {
  id: string;
  site_id: string;
  device_key_id: string;
  display_name: string;
  status: string;
  firmware_version: string | null;
  last_seen_at: string | null;
};

export type DeviceSensor = {
  id: string;
  sensor_catalog_id: string;
  sensor_code: SensorCode;
  canonical_unit: string;
  sensor_slot: string;
  model: string | null;
  serial_number: string | null;
  installed_at: string;
};

export type DeviceProvisioned = Device & { device_secret: string };
export type Membership = {
  id: string;
  site_id: string;
  user_id: string;
  role_id: string;
  granted_at: string;
  user_email: string;
  display_name: string;
  role_code: 'owner' | 'operator' | 'viewer';
};

export type AlertRecord = {
  id: string;
  site_id: string;
  severity: 'info' | 'warning' | 'critical';
  status: 'open' | 'acknowledged' | 'resolved';
  alert_type: string;
  title: string;
  description: string | null;
  created_at: string;
  resolved_at: string | null;
};

export type NotificationRecord = {
  id: string;
  alert_id: string | null;
  channel: string;
  delivery_status: string;
  created_at: string;
  read_at: string | null;
};

export type PurificationCycle = {
  id: string;
  site_id: string;
  device_id: string | null;
  started_at: string;
  ended_at: string | null;
  status: 'planned' | 'running' | 'completed' | 'aborted';
  treatment_method: string | null;
  before_reading_batch_id: string | null;
  after_reading_batch_id: string | null;
};

export type FilterMaintenance = {
  id: string;
  filter_assembly_id: string;
  performed_at: string;
  action: 'inspection' | 'replacement' | 'cleaning' | 'other';
  notes: string | null;
};

export type FilterAssembly = {
  id: string;
  device_id: string;
  device_name: string;
  filter_type: string;
  serial_number: string | null;
  installed_at: string;
  last_maintenance_at: string | null;
  last_maintenance_action: string | null;
};

export type PredictionRecord = {
  id: string;
  model_name: string;
  model_version: string;
  output_kind: string;
  predicted_value: Scalar;
  predicted_unit: string | null;
  predicted_label: string | null;
  confidence: Scalar;
  generated_at: string;
  limitations: string | null;
  probabilities: Record<string, Scalar>;
};

export type InferenceStatus = {
  status: 'available' | 'model_unavailable';
  model_name: string | null;
  model_version: string | null;
  message: string;
};

export type UserPreference = {
  preference_key: string;
  value: unknown;
  updated_at: string;
};

export type ToastMessage = {
  id: string;
  title: string;
  description?: string;
  kind: 'success' | 'error' | 'info';
};
export type ModelCatalogEntry = {
  name: string; version: string; algorithm: string; task: string;
  status: 'experimental' | 'validated' | 'unavailable' | 'retired';
  feature_schema: string; features: string[]; checksum: string; trained_at: string;
  dataset: { name: string; source: string; license: string; checksum: string };
  supported_conditions: string; limitations: string[]; available: boolean; blockers: string[];
};
export type ModelCatalog = {
  items: ModelCatalogEntry[]; experimental_enabled: boolean; note: string;
  comparison: { target: string; algorithm: string; split: string; n: string; mae: string; rmse: string; r2: string }[];
};
export type ParameterAssessment = {
  status: string; profile_title: string; source: string | null; source_kind: string; observed_at: string;
  limitations: string[]; certifies_drinking_water_safety: false;
  parameters: { sensor_code: string; value: number | string | null; status: string; reason: string }[];
};
export type TreatmentSessionRecord = {
  id: string; site_id: string; mode: 'observation' | 'simulation'; scenario: string | null;
  state: string; version: number; terminal: boolean; initiated_by_user_id: string; created_at: string; expires_at: string;
  physical_control_enabled: false;
  snapshot: { source_kind: string; simulation_notice?: string; readings: Record<string, { value: number | null; unit: string; quality: string; observed_at: string }> };
  decision: { engine_version: string; blockers: string[]; assessment: { parameter: string; value: number; unit: string; status: string }[]; recommendations: { stage: string | null; reason: string; supported: boolean }[]; stages: Record<string, string>; ml_status: string; explanation: string; can_simulate: boolean; unsupported_conditions: boolean; trends: Record<string, { change_per_hour: number }> };
  transitions: { sequence: number; from_state: string | null; to_state: string; reason: string; actor_user_id: string | null; occurred_at: string }[];
};
export type TreatmentProfileRecord = { id: string; version: string; reviewed_by_user_id: string; policy: { site_type: string; reference: string } };
