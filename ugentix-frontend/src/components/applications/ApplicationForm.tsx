import { useRef, useState, type FormEvent } from 'react';
import { Alert, Button, Input, Textarea } from '../ui';
import {
  focusFirstInvalid, hasErrors, validateApplicationName, validateDescription, validateTargetUrl, type FieldErrors,
} from '../../lib/validation';
import { getServiceErrorMessage } from '../../services/applications';
import type { ApplicationDraft } from '../../types/application';
import './applications.css';

type Field = keyof ApplicationDraft;

interface Props {
  initial?: ApplicationDraft;
  submitLabel: string;
  onSubmit: (draft: ApplicationDraft) => Promise<void>;
  onCancel: () => void;
}

const validate = (v: ApplicationDraft): FieldErrors<Field> => ({
  application_name: validateApplicationName(v.application_name),
  target_url: validateTargetUrl(v.target_url),
  description: validateDescription(v.description),
});

/** Shared by Add Application and Edit. Validates the URL text only; the URL is never contacted. */
export function ApplicationForm({ initial, submitLabel, onSubmit, onCancel }: Props) {
  const formRef = useRef<HTMLFormElement>(null);
  const [values, setValues] = useState<ApplicationDraft>(initial ?? { application_name: '', target_url: '', description: '' });
  const [errors, setErrors] = useState<FieldErrors<Field>>({});
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string>();

  const set = (key: Field, value: string) => setValues((v) => ({ ...v, [key]: value }));
  const check = (key: Field) => setErrors((e) => ({ ...e, [key]: validate(values)[key] }));

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const next = validate(values);
    setErrors(next);
    setFormError(undefined);
    if (hasErrors(next)) {
      requestAnimationFrame(() => focusFirstInvalid(formRef.current));
      return;
    }
    setSaving(true);
    try {
      await onSubmit(values);
    } catch (error) {
      setFormError(getServiceErrorMessage(error));
      setSaving(false);
    }
  }

  return (
    <form ref={formRef} className="app-form" onSubmit={handleSubmit} noValidate>
      {formError && <Alert tone="error">{formError}</Alert>}
      <Input
        label="Application name" name="application_name" placeholder="My web app" maxLength={80}
        value={values.application_name} error={errors.application_name} disabled={saving}
        onChange={(e) => set('application_name', e.target.value)} onBlur={() => check('application_name')}
      />
      <Input
        label="Target URL" name="target_url" type="url" inputMode="url" placeholder="https://example.com"
        hint="UGENTIX only stores this address. Nothing is opened or scanned from your browser."
        value={values.target_url} error={errors.target_url} disabled={saving}
        onChange={(e) => set('target_url', e.target.value)} onBlur={() => check('target_url')}
      />
      <Textarea
        label="Description (optional)" name="description" maxLength={500}
        hint={`${values.description.length}/500`}
        value={values.description} error={errors.description} disabled={saving}
        onChange={(e) => set('description', e.target.value)} onBlur={() => check('description')}
      />
      <div className="app-form__actions">
        <Button variant="secondary" onClick={onCancel} disabled={saving}>Cancel</Button>
        <Button type="submit" loading={saving} disabled={saving}>{submitLabel}</Button>
      </div>
    </form>
  );
}
