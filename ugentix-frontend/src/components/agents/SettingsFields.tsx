import { Checkbox, Input, Select } from '../ui';
import type { SettingDefinition } from '../../config/testConfig';

interface Props {
  definitions: SettingDefinition[];
  values: Record<string, unknown>;
  onChange: (next: Record<string, unknown>) => void;
  idPrefix: string;
}

/** Renders fields from a list of setting definitions. Renders nothing when the list is empty. */
export function SettingsFields({ definitions, values, onChange, idPrefix }: Props) {
  if (definitions.length === 0) return null;
  const set = (key: string, value: unknown) => onChange({ ...values, [key]: value });
  return (
    <div className="settings-fields">
      {definitions.map((d) => {
        const id = `${idPrefix}-${d.key}`;
        if (d.type === 'boolean') return <Checkbox key={d.key} id={id} label={d.label} checked={Boolean(values[d.key])} onChange={(e) => set(d.key, e.target.checked)} />;
        if (d.type === 'select') return <Select key={d.key} id={id} label={d.label} hint={d.description} options={d.options ?? []} value={String(values[d.key] ?? '')} onChange={(e) => set(d.key, e.target.value)} />;
        if (d.type === 'number') return <Input key={d.key} id={id} type="number" label={d.label} hint={d.description} min={d.min} max={d.max} value={String(values[d.key] ?? '')} onChange={(e) => set(d.key, e.target.value === '' ? undefined : Number(e.target.value))} />;
        return <Input key={d.key} id={id} label={d.label} hint={d.description} value={String(values[d.key] ?? '')} onChange={(e) => set(d.key, e.target.value)} />;
      })}
    </div>
  );
}

export function NoSettingsNote({ what }: { what: string }) {
  return (
    <p className="settings-note">
      No {what} parameters are defined yet. The draft interface contract leaves them open, so none are shown. This will be submitted as an empty object.
    </p>
  );
}
