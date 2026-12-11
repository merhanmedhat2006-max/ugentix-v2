import { api } from '../http';
import { call } from '../errors';
import type { AppNotification, UserProfile, UserSettings } from '../../types/account';
import type { AccountService } from './accountService';

export const realAccountService: AccountService = {
  mode: 'real',
  getProfile: () => call(() => api<UserProfile>('/account/profile')),
  updateProfile: (profile) => call(() => api<UserProfile>('/account/profile', { method: 'PUT', body: profile })),
  changePassword: (request) => call(() => api<void>('/account/change-password', { method: 'POST', body: request })),
  getSettings: () => call(() => api<UserSettings>('/account/settings')),
  saveSettings: (settings) => call(() => api<UserSettings>('/account/settings', { method: 'PUT', body: settings })),
  listNotifications: () => call(() => api<AppNotification[]>('/account/notifications')),
  markNotificationRead: (id) => call(() => api<void>(`/account/notifications/${encodeURIComponent(id)}/read`, { method: 'POST' })),
  markAllNotificationsRead: () => call(() => api<void>('/account/notifications/read-all', { method: 'POST' })),
};
