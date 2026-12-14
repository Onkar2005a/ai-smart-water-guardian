import { useSiteStore } from './site-store';
import { create } from 'zustand';
import {
  getCurrentUser,
  loadUserPreferences,
  loginRequest,
  logoutRequest,
  registerRequest,
  restoreSession,
  setAccessToken,
} from '../api/client';
import type { CurrentUser, OnboardingPreference, UserPreference } from '../types';

type AuthStatus = 'loading' | 'anonymous' | 'authenticated';

type AuthState = {
  status: AuthStatus;
  sessionMessage: string | null;
  user: CurrentUser | null;
  onboarding: OnboardingPreference | null;
  initialize: () => Promise<void>;
  refreshUser: () => Promise<void>;
  signIn: (email: string, password: string) => Promise<void>;
  register: (email: string, displayName: string, password: string) => Promise<void>;
  completeOnboarding: (preference: OnboardingPreference) => Promise<void>;
  signOut: () => Promise<void>;
};

let initialization: Promise<void> | null = null;

function readOnboarding(preferences: UserPreference[]): OnboardingPreference | null {
  const value = preferences.find((item) => item.preference_key === 'onboarding')?.value;
  if (!value || typeof value !== 'object') return null;
  const candidate = value as Partial<OnboardingPreference>;
  if (
    candidate.schema_version !== 1 ||
    (candidate.usage_type !== 'domestic' && candidate.usage_type !== 'industrial') ||
    (candidate.connection_mode !== 'hardware' && candidate.connection_mode !== 'simulation') ||
    !candidate.site_draft ||
    typeof candidate.completed !== 'boolean'
  ) return null;
  return candidate as OnboardingPreference;
}

export const useAuthStore = create<AuthState>((set) => ({
  status: 'loading',
  sessionMessage: null,
  user: null,
  onboarding: null,
  initialize: () => {
    if (!initialization) {
      initialization = (async () => {
        const session = await restoreSession<CurrentUser, UserPreference[]>();
        if (!session) {
          set({ status: 'anonymous', user: null, onboarding: null });
          return;
        }
        set({ status: 'authenticated', user: session.user, onboarding: readOnboarding(session.preferences) });
      })().catch((error: unknown) => {
        set({status:'anonymous',user:null,onboarding:null,
          sessionMessage:error instanceof Error ? error.message : 'Could not restore your session. Please sign in again.'});
      }).finally(() => {
        initialization = null;
      });
    }
    return initialization;
  },
  refreshUser: async () => {
    const user = await getCurrentUser<CurrentUser>();
    set({ user });
  },
  signIn: async (email, password) => {
    await loginRequest(email, password);
    try {
      const [user, preferences] = await Promise.all([
        getCurrentUser<CurrentUser>(),
        loadUserPreferences<UserPreference[]>(),
      ]);
      set({ status: 'authenticated', sessionMessage:null, user, onboarding: readOnboarding(preferences) });
    } catch (error) {
      setAccessToken(null);
      throw error;
    }
  },
  register: (email, displayName, password) => registerRequest({ email, display_name: displayName, password }),
  completeOnboarding: async (preference) => {
    // Site creation/provisioning persists the onboarding preference in the same
    // backend transaction; this only updates the in-memory session snapshot.
    set({ onboarding: preference });
  },
  signOut: async () => {
    try {
      await logoutRequest();
    } finally {
      useSiteStore.getState().selectSite(null);
      set({ status: 'anonymous', user: null, onboarding: null });
    }
  },
}));

export function hasCompletedOnboarding(value: OnboardingPreference | null | undefined): boolean {
  return value?.completed === true;
}
