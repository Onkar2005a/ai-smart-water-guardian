export type SiteRole = { site_id: string; role_code: 'operator' | 'viewer' };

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

export type OnboardingPreference = {
  schema_version: 1;
  completed: boolean;
  usage_type: 'domestic' | 'industrial';
  connection_mode: 'hardware' | 'simulation';
  site_draft: { name: string; timezone_name: string };
  completed_at: string;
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
