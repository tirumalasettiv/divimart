import { TextField } from "@/components/ui/text-field";

/** Reports a value only when it can be searched for: all four digits, or none. */
export function LastDigitsField({
  label,
  initial,
  onChange,
}: {
  label: string;
  initial: string;
  onChange: (digits: string) => void;
}) {
  return (
    <TextField
      label={label}
      inputMode="numeric"
      autoComplete="off"
      maxLength={4}
      defaultValue={initial}
      onChange={(event) => {
        const digits = event.target.value;
        if (/^(\d{4})?$/.test(digits)) onChange(digits);
      }}
    />
  );
}
