import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { AuthShell } from '../../components/auth/AuthShell';
import { Alert, Button, PasswordInput } from '../../components/ui';
import { Icon } from '../../icons';
import { authService, getAuthErrorMessage } from '../../services/auth';
import { PASSWORD_HINT, focusFirstInvalid, hasErrors, validateConfirmPassword, validateNewPassword, type FieldErrors } from '../../lib/validation';
import '../../components/auth/auth.css';

type Field = 'password' | 'confirm_password';
type Status = 'idle' | 'submitting' | 'success' | 'error';

export function ResetPasswordPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const token = params.get('token') ?? '';
  const formRef = useRef<HTMLFormElement>(null);
  const timer = useRef<number>();
  const [values, setValues] = useState({ password: '', confirm_password: '' });
  const [errors, setErrors] = useState<FieldErrors<Field>>({});
  const [status, setStatus] = useState<Status>('idle');
  const [formError, setFormError] = useState<string>();

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const validate = (): FieldErrors<Field> => ({
    password: validateNewPassword(values.password),
    confirm_password: validateConfirmPassword(values.password, values.confirm_password),
  });

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const next = validate();
    setErrors(next);
    setFormError(undefined);
    if (hasErrors(next)) {
      requestAnimationFrame(() => focusFirstInvalid(formRef.current));
      return;
    }
    setStatus('submitting');
    try {
      await authService.resetPassword({ reset_token: token, new_password: values.password });
      setStatus('success');
      timer.current = window.setTimeout(() => navigate('/login'), 2000);
    } catch (err) {
      setFormError(getAuthErrorMessage(err));
      setStatus('error');
    }
  }

  if (!token) {
    return (
      <AuthShell
        title="Reset link missing"
        footer={<p><Link to="/login" className="auth__link">Back to log in</Link></p>}
      >
        <div className="auth__success">
          <Alert tone="error">This page needs a reset link. Request a new one to continue.</Alert>
          <Button to="/forgot-password">Request a reset link</Button>
        </div>
      </AuthShell>
    );
  }

  if (status === 'success') {
    return (
      <AuthShell title="Password updated">
        <div className="auth__success">
          <div className="ux-state__icon"><Icon name="success" size={28} /></div>
          <p>Your password was changed. Taking you to log in…</p>
          <Button to="/login">Go to log in</Button>
        </div>
      </AuthShell>
    );
  }

  const busy = status === 'submitting';
  return (
    <AuthShell
      title="Set a new password"
      subtitle="Choose a password you have not used before."
      footer={<p><Link to="/login" className="auth__link">Back to log in</Link></p>}
    >
      <form ref={formRef} className="auth__form" onSubmit={onSubmit} noValidate>
        {status === 'error' && formError && (
          <Alert tone="error">{formError} <Link to="/forgot-password" className="auth__link">Request a new link</Link></Alert>
        )}
        <PasswordInput
          label="New password" name="password" autoComplete="new-password" hint={PASSWORD_HINT}
          value={values.password} error={errors.password} disabled={busy}
          onChange={(e) => setValues((v) => ({ ...v, password: e.target.value }))}
          onBlur={() => setErrors((e) => ({ ...e, password: validate().password }))}
        />
        <PasswordInput
          label="Confirm password" name="confirm_password" autoComplete="new-password"
          value={values.confirm_password} error={errors.confirm_password} disabled={busy}
          onChange={(e) => setValues((v) => ({ ...v, confirm_password: e.target.value }))}
          onBlur={() => setErrors((e) => ({ ...e, confirm_password: validate().confirm_password }))}
        />
        <Button type="submit" size="lg" fullWidth loading={busy}>Save password</Button>
      </form>
    </AuthShell>
  );
}
