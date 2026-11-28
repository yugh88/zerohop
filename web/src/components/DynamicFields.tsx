import type { FieldDef } from '../api/types';
import { Field, Select, TextInput } from './ui';

export function missingRequired(fields: FieldDef[], values: Record<string, string>): boolean {
  return fields.some((f) => f.required && !(values[f.key] ?? '').trim());
}

export function DynamicFields({
  fields,
  values,
  errors,
  onChange,
}: {
  fields: FieldDef[];
  values: Record<string, string>;
  errors: Record<string, string>;
  onChange: (key: string, value: string) => void;
}) {
  return (
    <>
      {fields.map((f) => {
        const error = errors[`fields.${f.key}`];
        return (
          <Field key={f.key} label={f.label} required={f.required} error={error}>
            {(id, describedBy) =>
              f.kind === 'select' ? (
                <Select
                  id={id}
                  value={values[f.key] ?? ''}
                  invalid={!!error}
                  aria-describedby={describedBy}
                  onChange={(e) => onChange(f.key, e.target.value)}
                >
                  <option value="">Choose…</option>
                  {f.options.map((o) => (
                    <option key={o} value={o}>
                      {o}
                    </option>
                  ))}
                </Select>
              ) : (
                <TextInput
                  id={id}
                  type={f.kind === 'date' ? 'date' : 'text'}
                  value={values[f.key] ?? ''}
                  invalid={!!error}
                  aria-describedby={describedBy}
                  onChange={(e) => onChange(f.key, e.target.value)}
                />
              )
            }
          </Field>
        );
      })}
    </>
  );
}
