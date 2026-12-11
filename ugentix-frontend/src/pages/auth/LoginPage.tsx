import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AuthShell } from '../../components/auth/AuthShell';
import { Alert, Button, Checkbox, Input, PasswordInput } from '../../components/ui';
import { authService, getAuthErrorMessage } from '../../services/auth';
import { focusFirstInvalid, hasErrors, validateEmail, validateRequired, type FieldErrors } from '../../lib/validation';
import '../../components/auth/auth.css';

type Field = 'email' | 'password';
type Status = 'idle' | 'submitting' | 'success' | 'error';

const validators: Record<Field, (v: { email: string; password: string }) => string | undefined> = {
  email: (v) => validateEmail(v.email),
  password: (v) => validateRequired(v.password, 'Enter your password.'),
};

export function LoginPage() {
  const navigate = useNavigate();
  const formRef = useRef<HTMLFormElement>(null);
  const timer = useRef<number>();
  const [values, setValues] = useState({ email: '', password: '', remember_me: false });
  const [errors, setErrors] = useState<FieldErrors<Field>>({});
  const [status, setStatus] = useState<Status>('idle');
  const [formError, setFormError] = useState<string>();

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const checkField = (field: Field) => setErrors((e) => ({ ...e, [field]: validators[field](values) }));

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const next: FieldErrors<Field> = { email: validators.email(values), password: validators.password(values) };
    setErrors(next);
    setFormError(undefined);
    if (hasErrors(next)) {
      // Wait for aria-invalid to render, then focus the first problem.
      requestAnimationFrame(() => focusFirstInvalid(formRef.current));
      return;
    }
    setStatus('submitting');
    try {
      await authService.login({ email: values.email.trim(), password: values.password, remember_me: values.remember_me });
      setStatus('success');
      timer.current = window.setTimeout(() => navigate('/dashboard'), 1200);
    } catch (error) {
      setFormError(getAuthErrorMessage(error));
      setStatus('error');
    }
  }

  const busy = status === 'submitting' || status === 'success';

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Log in to your UGENTIX account."
      footer={<p>New to UGENTIX? <Link to="/signup" className="auth__link">Create an account</Link></p>}
    >
      <form ref={formRef} className="auth__form" onSubmit={onSubmit} noValidate>
        {status === 'error' && formError && <Alert tone="error">{formError}</Alert>}
        {status === 'success' && <Alert tone="success">Logged in. Taking you to the dashboard…</Alert>}
        <Input
          label="Email" type="email" name="email" autoComplete="email" inputMode="email" placeholder="name@example.com"
          value={values.email} error={errors.email} disabled={busy}
          onChange={(e) => setValues((v) => ({ ...v, email: e.target.value }))} onBlur={() => checkField('email')}
        />
        <PasswordInput
          label="Password" name="password" autoComplete="current-password"
          value={values.password} error={errors.password} disabled={busy}
          onChange={(e) => setValues((v) => ({ ...v, password: e.target.value }))} onBlur={() => checkField('password')}
        />
        <div className="auth__row">
          <Checkbox
            label="Remember me" name="remember_me" checked={values.remember_me} disabled={busy}
            onChange={(e) => setValues((v) => ({ ...v, remember_me: e.target.checked }))}
          />
          <Link to="/forgot-password" className="auth__link">Forgot password?</Link>
        </div>
        <Button type="submit" size="lg" fullWidth loading={status === 'submitting'} disabled={busy}>Log in</Button>
      </form>
    </AuthShell>
  );
}
