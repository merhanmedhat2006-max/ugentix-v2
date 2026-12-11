import { useEffect, useState } from 'react';
import { Alert, Button, Card, Checkbox, ErrorState, LoadingState, Select } from '../../components/ui';
import { useLanguage } from '../../i18n/LanguageContext';
import { useAsyncData } from '../../hooks/useAsyncData';
import { accountService } from '../../services/account';
import { errorText } from '../../services/simulations';
import type { LanguageCode, NotificationPreferences, UserSettings } from '../../types/account';
import '../../components/applications/applications.css';
import '../../components/account/account.css';

const LANGUAGES = [{ value: 'en', label: 'English' }, { value: 'ar', label: 'Arabic (العربية)' }];
const PREFS: { key: keyof NotificationPreferences; label: string }[] = [
  { key: 'simulation_completed', label: 'Simulation completed' },
  { key: 'simulation_failed', label: 'Simulation failed' },
  { key: 'new_report_available', label: 'New report available' },
  { key: 'new_issue_detected', label: 'New issue detected' },
];

export function SettingsPage() {
  const { data, error, loading, reload } = useAsyncData(() => accountService.getSettings(), []);
  const { language, setLanguage } = useLanguage();
  const [draft, setDraft] = useState<UserSettings | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string>();

  useEffect(() => { if (data) setDraft(data); }, [data]);
  const dirty = !!data && !!draft && JSON.stringify(data.notification_preferences) !== JSON.stringify(draft.notification_preferences);

  async function save() {
    if (!draft) return;
    setSaving(true); setSaved(false); setSaveError(undefined);
    try { await accountService.saveSettings(draft); setSaved(true); reload(); }
    catch (e) { setSaveError(errorText(e)); }
    finally { setSaving(false); }
  }
  const change = (fn: (d: UserSettings) => UserSettings) => { setDraft((d) => (d ? fn(d) : d)); setSaved(false); };

  return (
    <div className="page">
      <div className="page-head"><div><h1>Settings</h1><p>Account and notification preferences.</p></div></div>
      {loading && !draft && <LoadingState label="Loading settings…" />}
      {error != null && <ErrorState message={errorText(error)} onRetry={reload} />}
      {draft && (
        <>
          <div className="acct-grid">
            <Card title="Account preferences">
              <div className="acct-form">
                <Select label="Language" options={LANGUAGES} value={language} hint="Changes the whole website right away. The choice is kept in this browser." onChange={(e) => { setLanguage(e.target.value as LanguageCode); setSaved(false); }} />
                <div>
                  <p className="ux-label" style={{ margin: 0 }}>Theme</p>
                  <p style={{ margin: 0 }}>Light. Other themes are not supported yet.</p>
                </div>
              </div>
            </Card>
            <Card title="Notification preferences">
              <fieldset className="acct-checks" style={{ border: 0, padding: 0, margin: 0 }}>
                <legend className="sr-only">Notify me about</legend>
                {PREFS.map((p) => (
                  <Checkbox key={p.key} label={p.label} checked={draft.notification_preferences[p.key]} onChange={(e) => change((d) => ({ ...d, notification_preferences: { ...d.notification_preferences, [p.key]: e.target.checked } }))} />
                ))}
              </fieldset>
              <p className="settings-note" style={{ marginBottom: 0, marginTop: 'var(--space-3)' }}>Preferences are saved only. The Notifications page lists every notification the backend recorded.</p>
            </Card>
          </div>
          {saved && <Alert tone="success">Settings saved. They reset when you reload.</Alert>}
          {saveError && <Alert tone="error">{saveError}</Alert>}
          <div className="acct-actions">
            <Button onClick={save} loading={saving} disabled={!dirty}>Save changes</Button>
            <Button variant="secondary" disabled={!dirty || saving} onClick={() => data && setDraft(data)}>Discard changes</Button>
          </div>
        </>
      )}
    </div>
  );
}
