import { useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { AuthShell } from '../../components/auth/AuthShell';
import { Alert, Button, Input } from '../../components/ui';
import { Icon } from '../../icons';
import { authService, getAuthErrorMessage } from '../../services/auth';
import { focusFirstInvalid, validateEmail } from '../../lib/validation';
import '../../components/auth/auth.css';

type Status = 'idle' | 'submitting' | 'sent' | 'error';

export function ForgotPasswordPage() {
  const formRef = useRef<HTMLFormElement>(null);
  const [email, setEmail] = useState('');
  const [error, setError] = useState<string>();
  const [status, setStatus] = useState<Status>('idle');
  const [formError, setFormError] = useState<string>();

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const problem = validateEmail(email);
    setError(problem);
    setFormError(undefined);
    if (problem) {
      requestAnimationFrame(() => focusFirstInvalid(formRef.current));
      return;
    }
    setStatus('submitting');
    try {
      await authService.requestPasswordReset({ email: email.trim() });
      setStatus('sent');
    } catch (err) {
      setFormError(getAuthErrorMessage(err));
      setStatus('error');
    }
  }

  if (status === 'sent') {
    return (
      <AuthShell title="Check your email" footer={<p><Link to="/login" className="auth__link">Back to log in</Link></p>}>
        <div className="auth__success">
          <div className="ux-state__icon"><Icon name="mail" size={28} /></div>
          <p>If an account exists for <strong>{email.trim()}</strong>, a reset link will be sent. The link is planned to expire after a short time.</p>
          <Button variant="secondary" onClick={() => setStatus('idle')}>Use a different email</Button>
        </div>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Forgot your password?"
      subtitle="Enter your email and we will send you a link to reset it."
      footer={<p><Link to="/login" className="auth__link">Back to log in</Link></p>}
    >
      <form ref={formRef} className="auth__form" onSubmit={onSubmit} noValidate>
        {status === 'error' && formError && <Alert tone="error">{formError}</Alert>}
        <Input
          label="Email" type="email" name="email" autoComplete="email" inputMode="email" placeholder="name@example.com"
          value={email} error={error} disabled={status === 'submitting'}
          onChange={(e) => setEmail(e.target.value)} onBlur={() => setError(validateEmail(email))}
        />
        <Button type="submit" size="lg" fullWidth loading={status === 'submitting'}>Send reset link</Button>
      </form>
    </AuthShell>
  );
}
