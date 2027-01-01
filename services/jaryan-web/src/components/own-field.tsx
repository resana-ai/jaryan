import { useTranslations } from "next-intl";
import type { OwnField } from "@/lib/pipeline";
import { DateField, SelectField, TextField } from "./form-field";

/** The input of one field that the person added to their cards. */
export function OwnFieldInput({ field, value }: { field: OwnField; value: string }) {
  const t = useTranslations("pipeline");
  const name = `extra.${field.key}`;
  if (field.kind === "date") return <DateField name={name} label={field.name} defaultValue={value || null} />;
  if (field.kind === "choice") {
    const options = (field.options ?? []).map((option) => ({ value: option, label: option }));
    if (value && !field.options?.includes(value)) options.unshift({ value, label: t("retiredChoice", { value }) });
    return <SelectField name={name} label={field.name} defaultValue={value} options={[{ value: "", label: t("none") }, ...options]} />;
  }
  return (
    <div>
      {field.kind === "number" ? <input type="hidden" name={`number.${field.key}`} value="1" /> : null}
      <TextField
        name={name}
        label={field.name}
        maxLength={500}
        defaultValue={value}
        {...(field.kind === "link" ? { type: "url", dir: "ltr", placeholder: "https://" } : field.kind === "number" ? { inputMode: "decimal" as const } : {})}
      />
    </div>
  );
}
