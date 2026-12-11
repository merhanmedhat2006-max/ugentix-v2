/**
 * PROPOSED account data shapes. INTERFACES.md does not define profile, settings or notifications yet.
 * Field names are snake_case like the rest of the project. Replace with the agreed contract later.
 */
export interface UserProfile {
  full_name: string;
  email: string;
  /** null when the user has no image. */
  profile_image_url: string | null;
}

export interface NotificationPreferences {
  simulation_completed: boolean;
  simulation_failed: boolean;
  new_report_available: boolean;
  new_issue_detected: boolean;
}

export type LanguageCode = 'en' | 'ar';

export interface UserSettings {
  language: LanguageCode;
  notification_preferences: NotificationPreferences;
}

export type NotificationType = 'simulation_completed' | 'simulation_failed' | 'new_report_available' | 'new_issue_detected';

export interface AppNotification {
  notification_id: string;
  notification_type: NotificationType;
  message: string;
  /** ISO 8601. */
  created_at: string;
  is_read: boolean;
  /** Page the notification is about. */
  link_to: string;
}

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}
