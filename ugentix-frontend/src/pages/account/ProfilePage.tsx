import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react';
import { Alert, Button, Card, ErrorState, Input, LoadingState, PasswordInput } from '../../components/ui';
import { useAsyncData } from '../../hooks/useAsyncData';
import { focusFirstInvalid, hasErrors, PASSWORD_HINT, validateConfirmPassword, validateEmail, validateFullName, validateNewPassword, validateRequired, type FieldErrors } from '../../lib/validation';
import { accountService } from '../../services/account';
import { errorText } from '../../services/simulations';
import '../../components/applications/applications.css';
import '../../components/account/account.css';

const initials = (name: string) => name.trim().split(/\s+/).slice(0, 2).map((p) => p[0]?.toUpperCase() ?? '').join('') || '?';

export function ProfilePage() {
  const { data, error, loading, reload } = useAsyncData(() => accountService.getProfile(), []);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [image, setImage] = useState<string | null>(null);
  const [imageError, setImageError] = useState<string>();
  const [errors, setErrors] = useState<FieldErrors<'name' | 'email'>>({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string>();
  const formRef = useRef<HTMLFormElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => { if (data) { setName(data.full_name); setEmail(data.email); setImage(data.profile_image_url); } }, [data]);
  useEffect(() => () => { if (image?.startsWith('blob:')) URL.revokeObjectURL(image); }, [image]);

  function onFile(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    if (!/^image\/(png|jpe?g|webp|gif)$/.test(f.type)) { setImageError('Choose a PNG, JPG, WebP or GIF image.'); return; }
    if (f.size > 2 * 1024 * 1024) { setImageError('The image must be 2 MB or smaller.'); return; }
    setImageError(undefined);
    setSaved(false);
    setImage(URL.createObjectURL(f));
  }

  async function onSave(e: FormEvent) {
    e.preventDefault();
    const next = { name: validateFullName(name), email: validateEmail(email) };
    setErrors(next); setSaved(false); setSaveError(undefined);
    if (hasErrors(next)) { requestAnimationFrame(() => focusFirstInvalid(formRef.current)); return; }
    setSaving(true);
    try { await accountService.updateProfile({ full_name: name, email }); setSaved(true); reload(); }
    catch (err) { setSaveError(errorText(err)); }
    finally { setSaving(false); }
  }

  return (
    <div className="page">
      <div className="page-head"><div><h1>Profile</h1><p>Your name, email and profile image.</p></div></div>
      {loading && !data && <LoadingState label="Loading profile…" />}
      {error != null && <ErrorState message={errorText(error)} onRetry={reload} />}
      {data && (
        <div className="acct-grid">
          <Card title="User information">
            <form ref={formRef} className="acct-form" onSubmit={onSave} noValidate>
              <div className="acct-avatar">
                <div className="acct-avatar__img">{image ? <img src={image} alt="Your profile preview" /> : <span aria-hidden="true">{initials(name)}</span>}</div>
                <div style={{ display: 'grid', gap: 'var(--space-2)' }}>
                  <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp,image/gif" className="sr-only" id="profile-image" aria-label="Profile image file" onChange={onFile} />
                  <div className="acct-actions">
                    <Button type="button" variant="secondary" size="sm" onClick={() => fileRef.current?.click()}>Choose image</Button>
                    {image && <Button type="button" variant="secondary" size="sm" onClick={() => { setImage(null); setSaved(false); }}>Remove image</Button>}
                  </div>
                  <p className="settings-note" style={{ margin: 0 }}>Preview only. The image is not uploaded or saved.</p>
                  {imageError && <p role="alert" style={{ margin: 0, color: 'var(--color-danger)' }}>{imageError}</p>}
                </div>
              </div>
              <Input label="Name" name="name" autoComplete="name" value={name} error={errors.name} onChange={(e) => { setName(e.target.value); setSaved(false); }} />
              <Input label="Email" name="email" type="email" autoComplete="email" value={email} error={errors.email} onChange={(e) => { setEmail(e.target.value); setSaved(false); }} />
              {saved && <Alert tone="success">Profile updated.</Alert>}
              {saveError && <Alert tone="error">{saveError}</Alert>}
              <div className="acct-actions"><Button type="submit" loading={saving}>Save profile</Button></div>
            </form>
          </Card>
          <ChangePassword />
        </div>
      )}
    </div>
  );
}

type PwField = 'current' | 'next' | 'confirm';

function ChangePassword() {
  const [v, setV] = useState({ current: '', next: '', confirm: '' });
  const [errors, setErrors] = useState<FieldErrors<PwField>>({});
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [fail, setFail] = useState<string>();
  const ref = useRef<HTMLFormElement>(null);
  const set = (k: PwField) => (e: ChangeEvent<HTMLInputElement>) => { setV((s) => ({ ...s, [k]: e.target.value })); setDone(false); };

  async function submit(e: FormEvent) {
    e.preventDefault();
    const next: FieldErrors<PwField> = {
      current: validateRequired(v.current, 'Enter your current password.'),
      next: validateNewPassword(v.next) ?? (v.next && v.next === v.current ? 'Use a password different from the current one.' : undefined),
      confirm: validateConfirmPassword(v.next, v.confirm),
    };
    setErrors(next); setDone(false); setFail(undefined);
    if (hasErrors(next)) { requestAnimationFrame(() => focusFirstInvalid(ref.current)); return; }
    setBusy(true);
    try { await accountService.changePassword({ current_password: v.current, new_password: v.next }); setDone(true); setV({ current: '', next: '', confirm: '' }); }
    catch (err) { setFail(errorText(err)); }
    finally { setBusy(false); }
  }

  return (
    <Card title="Change password">
      <form ref={ref} className="acct-form" onSubmit={submit} noValidate>
        <PasswordInput label="Current password" autoComplete="current-password" value={v.current} error={errors.current} onChange={set('current')} />
        <PasswordInput label="New password" autoComplete="new-password" hint={PASSWORD_HINT} value={v.next} error={errors.next} onChange={set('next')} />
        <PasswordInput label="Confirm new password" autoComplete="new-password" value={v.confirm} error={errors.confirm} onChange={set('confirm')} />
        {done && <Alert tone="success">Demo only: no password was changed because no account system is connected.</Alert>}
        {fail && <Alert tone="error">{fail}</Alert>}
        <div className="acct-actions"><Button type="submit" loading={busy}>Change password</Button></div>
        <p className="settings-note" style={{ margin: 0 }}>Demo: a current password of “wrong” shows the error state.</p>
      </form>
    </Card>
  );
}
