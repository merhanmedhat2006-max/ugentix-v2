import type { AppNotification, ChangePasswordRequest, UserProfile, UserSettings } from '../../types/account';

export interface AccountService {
  readonly mode: 'mock' | 'real';
  getProfile(): Promise<UserProfile>;
  updateProfile(profile: Pick<UserProfile, 'full_name' | 'email'>): Promise<UserProfile>;
  changePassword(request: ChangePasswordRequest): Promise<void>;
  getSettings(): Promise<UserSettings>;
  saveSettings(settings: UserSettings): Promise<UserSettings>;
  listNotifications(): Promise<AppNotification[]>;
  markNotificationRead(notification_id: string): Promise<void>;
  markAllNotificationsRead(): Promise<void>;
}
