/** Frontend validation helpers. Each returns an error message, or undefined when the value is valid. */
export type FieldErrors<K extends string> = Partial<Record<K, string>>;

export const PASSWORD_HINT = 'At least 8 characters, with a letter and a number.';

export function validateEmail(value: string): string | undefined {
  const v = value.trim();
  if (!v) return 'Enter your email address.';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)) return 'Enter a valid email address, like name@example.com.';
  return undefined;
}

export function validateRequired(value: string, message: string): string | undefined {
  return value ? undefined : message;
}

export function validateFullName(value: string): string | undefined {
  const v = value.trim();
  if (!v) return 'Enter your full name.';
  if (v.length < 2) return 'Your name must be at least 2 characters.';
  return undefined;
}

export function validateNewPassword(value: string): string | undefined {
  if (!value) return 'Create a password.';
  if (value.length < 8) return 'Use at least 8 characters.';
  if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return 'Include at least one letter and one number.';
  return undefined;
}

export function validateConfirmPassword(password: string, confirm: string): string | undefined {
  if (!confirm) return 'Confirm your password.';
  if (password !== confirm) return 'The passwords do not match.';
  return undefined;
}

export function hasErrors(errors: Record<string, string | undefined>): boolean {
  return Object.values(errors).some(Boolean);
}

/** Moves keyboard focus to the first invalid field in a form. */
export function focusFirstInvalid(form: HTMLFormElement | null): void {
  form?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
}

export function validateApplicationName(value: string): string | undefined {
  const v = value.trim();
  if (!v) return 'Enter an application name.';
  if (v.length < 2) return 'The name must be at least 2 characters.';
  if (v.length > 80) return 'The name must be 80 characters or fewer.';
  return undefined;
}

/** Checks the text only. The URL is never opened or contacted from the browser. */
export function validateTargetUrl(value: string): string | undefined {
  const v = value.trim();
  if (!v) return 'Enter the target URL.';
  if (/\s/.test(v)) return 'The URL cannot contain spaces.';
  if (!/^https?:\/\//i.test(v)) return 'Start the URL with http:// or https://, for example https://example.com.';
  let url: URL;
  try { url = new URL(v); } catch { return 'Enter a valid URL, like https://example.com.'; }
  const host = url.hostname;
  if (!host || (!host.includes('.') && host !== 'localhost')) return 'Enter a valid URL with a domain name, like https://example.com.';
  if (url.username || url.password) return 'Remove the username and password from the URL.';
  return undefined;
}

export function validateDescription(value: string): string | undefined {
  return value.length > 500 ? 'The description must be 500 characters or fewer.' : undefined;
}
