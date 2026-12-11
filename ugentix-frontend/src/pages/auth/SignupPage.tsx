import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { AuthShell } from '../../components/auth/AuthShell';
import { Alert, Badge, Button, Checkbox, Input, PasswordInput } from '../../components/ui';
import { PRICING_CONFIG } from '../../config/pricing';
import { authService, getAuthErrorMessage } from '../../services/auth';
import {
  PASSWORD_HINT, focusFirstInvalid, hasErrors, validateConfirmPassword, validateEmail,
  validateFullName, validateNewPassword, type FieldErrors,
} from '../../lib/validation';
import '../../components/auth/auth.css';

type Field = 'full_name' | 'email' | 'password' | 'confirm_password' | 'terms' | 'invite_code';
type Status = 'idle' | 'submitting' | 'success' | 'error';
interface Values { full_name: string; email: string; password: string; confirm_password: string; terms: boolean; invite_code: string }

const validate = (v: Values): FieldErrors<Field> => ({
  full_name: validateFullName(v.full_name),
  email: validateEmail(v.email),
  password: validateNewPassword(v.password),
  confirm_password: validateConfirmPassword(v.password, v.confirm_password),
  terms: v.terms ? undefined : 'You need to accept the terms to create an account.',
});

export function SignupPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const plan = PRICING_CONFIG.plans.find((p) => p.id === params.get('plan'));
  const formRef = useRef<HTMLFormElement>(null);
  const timer = useRef<number>();
  const [values, setValues] = useState<Values>({ full_name: '', email: '', password: '', confirm_password: '', terms: false, invite_code: '' });
  const [errors, setErrors] = useState<FieldErrors<Field>>({});
  const [status, setStatus] = useState<Status>('idle');
  const [formError, setFormError] = useState<string>();

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const set = <K extends keyof Values>(key: K, value: Values[K]) => setValues((v) => ({ ...v, [key]: value }));
  const checkField = (field: Field) => setErrors((e) => ({ ...e, [field]: validate(values)[field] }));

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const next = validate(values);
    setErrors(next);
    setFormError(undefined);
    if (hasErrors(next)) {
      requestAnimationFrame(() => focusFirstInvalid(formRef.current));
      return;
    }
    setStatus('submitting');
    try {
      await authService.signup({ full_name: values.full_name.trim(), email: values.email.trim(), password: values.password, terms_accepted: values.terms, invite_code: values.invite_code.trim() });
      setStatus('success');
      timer.current = window.setTimeout(() => navigate('/dashboard'), 1400);
    } catch (error) {
      setFormError(getAuthErrorMessage(error));
      setStatus('error');
    }
  }

  const busy = status === 'submitting' || status === 'success';

  return (
    <AuthShell
      title="Create your account"
      subtitle="Start testing with AI virtual users."
      footer={<p>Already have an account? <Link to="/login" className="auth__link">Log in</Link></p>}
    >
      {plan && (
        <p style={{ marginBottom: 'var(--space-4)' }}>
          Selected plan: <Badge tone="info">{plan.name}</Badge>{!PRICING_CONFIG.finalized && <> <Badge tone="warning">Placeholder pricing</Badge></>}
        </p>
      )}
      <form ref={formRef} className="auth__form" onSubmit={onSubmit} noValidate>
        {status === 'error' && formError && <Alert tone="error">{formError}</Alert>}
        {status === 'success' && <Alert tone="success">Account created. Taking you to the dashboard…</Alert>}
        <Input
          label="Full name" name="full_name" autoComplete="name" placeholder="Your full name"
          value={values.full_name} error={errors.full_name} disabled={busy}
          onChange={(e) => set('full_name', e.target.value)} onBlur={() => checkField('full_name')}
        />
        <Input
          label="Email" type="email" name="email" autoComplete="email" inputMode="email" placeholder="name@example.com"
          value={values.email} error={errors.email} disabled={busy}
          onChange={(e) => set('email', e.target.value)} onBlur={() => checkField('email')}
        />
        <PasswordInput
          label="Password" name="password" autoComplete="new-password" hint={PASSWORD_HINT}
          value={values.password} error={errors.password} disabled={busy}
          onChange={(e) => set('password', e.target.value)} onBlur={() => checkField('password')}
        />
        <PasswordInput
          label="Confirm password" name="confirm_password" autoComplete="new-password"
          value={values.confirm_password} error={errors.confirm_password} disabled={busy}
          onChange={(e) => set('confirm_password', e.target.value)} onBlur={() => checkField('confirm_password')}
        />
        <Input
          label="Invite code (only if the site owner gave you one)" name="invite_code" autoComplete="off" placeholder="Leave empty when signups are open"
          value={values.invite_code} error={errors.invite_code} disabled={busy}
          onChange={(e) => set('invite_code', e.target.value)}
        />
        <Checkbox
          label="I accept the Terms of Service and Privacy Policy (not published yet)" name="terms"
          checked={values.terms} error={errors.terms} disabled={busy}
          onChange={(e) => set('terms', e.target.checked)}
        />
        <Button type="submit" size="lg" fullWidth loading={status === 'submitting'} disabled={busy}>Create account</Button>
      </form>
    </AuthShell>
  );
}
