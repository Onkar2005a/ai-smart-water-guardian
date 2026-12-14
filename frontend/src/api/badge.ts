import {loadUserPreferences} from './client';
import type {UserPreference} from '../types';
export async function loadBadge(){
  const rows=await loadUserPreferences<UserPreference[]>();
  const value=rows.find(row=>row.preference_key==='show_unread')?.value;
  return !(value && typeof value==='object' && 'enabled' in value && value.enabled===false);
}
