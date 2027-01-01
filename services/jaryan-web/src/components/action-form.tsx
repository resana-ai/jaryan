"use client";

import { Alert } from "@resana/ui/alert";
import { Button, type ButtonProps } from "@resana/ui/button";
import { ConfirmDialog } from "@resana/ui/dialog";
import { toast } from "@resana/ui/toast";
import { useTranslations } from "next-intl";
import {
  createContext,
  Fragment,
  type ReactNode,
  useActionState,
  useContext,
  useEffect,
  useRef,
  useState,
  useTransition,
} from "react";
import { useFormStatus } from "react-dom";
import type { ActionResult, FormAction } from "@/lib/action-result";

const FieldErrors = createContext<Record<string, string> | undefined>(undefined);

/** The API's message for one field of the surrounding {@link ActionForm}, if it rejected it. */
export function useFieldError(name: string): string | undefined {
  return useContext(FieldErrors)?.[name];
}

function report(result: ActionResult, fallback: string | undefined, source: "form" | "button") {
  if (result.ok) {
    const title = result.message ?? fallback;
    if (title) toast({ title, tone: "success" });
  } else if (source === "button" || !result.error.fields) {
    toast({ title: result.error.title, description: result.error.detail ?? undefined, tone: "danger" });
  }
}

/**
 * Next keeps a page that was left in the document, hidden and with its state. What was typed there must not wait for
 * the next visit (a new card would open with the last one's title), so its forms start again when the page is hidden.
 */
export function Fresh({ children }: { children: ReactNode }) {
  const [visit, setVisit] = useState(0);
  useEffect(() => () => setVisit((n) => n + 1), []);
  return <Fragment key={visit}>{children}</Fragment>;
}

/**
 * A form posting to a server action: pending state for its {@link SubmitButton}, a toast for the
 * outcome, per-field API errors, and an Idempotency-Key that stays the same until it succeeds.
 */
export function ActionForm<T>({
  action,
  success,
  onSuccess,
  reset = false,
  keep = false,
  className,
  children,
  id,
  "aria-label": ariaLabel,
}: {
  action: FormAction<T>;
  /** Lets inputs elsewhere on the page join this form with `form={id}` (row checkboxes). */
  id?: string;
  /** Toast after success when the action itself returns no message. */
  success?: string;
  onSuccess?: (result: Extract<ActionResult<T>, { ok: true }>) => void;
  /** Clear the inputs after success (note boxes, "add" forms). */
  reset?: boolean;
  /** Leave what was typed after success too, for a form the person comes back to. */
  keep?: boolean;
  className?: string;
  children: ReactNode;
  "aria-label"?: string;
}) {
  const [key, setKey] = useState(() => crypto.randomUUID());
  // React resets the form when the action commits. A second, earlier reset can
  // clear the next entry's fields while the person is already filling them in.
  const hold = useRef(false);
  // The response only covers the submitted values. React must not reset
  // the next draft if the person started typing while the request was pending.
  const editedAfterSubmit = useRef<boolean | null>(null);
  const [state, dispatch] = useActionState(async (_: ActionResult<T> | null, form: FormData) => {
    editedAfterSubmit.current = false;
    const result = await action(form);
    hold.current = !result.ok || (keep && !reset);
    report(result, success, "form");
    if (result.ok) {
      setKey(crypto.randomUUID());
      onSuccess?.(result);
    }
    return result;
  }, null);
  const fields = state && !state.ok ? state.error.fields : undefined;
  return (
    <form
      id={id}
      action={dispatch}
      onChangeCapture={() => {
        if (editedAfterSubmit.current !== null) editedAfterSubmit.current = true;
      }}
      onResetCapture={(event) => {
        if (hold.current || editedAfterSubmit.current) {
          // Radix controls have native form reset listeners. Intercept before
          // those listeners can undo the choices the person is about to retry.
          event.preventDefault();
          event.stopPropagation();
        }
        editedAfterSubmit.current = null;
        hold.current = false;
      }}
      className={className}
      aria-label={ariaLabel}
    >
      <input type="hidden" name="_idem" value={key} />
      <FieldErrors.Provider value={fields}>
        {fields ? (
          <Alert tone="danger" title={state && !state.ok ? state.error.title : undefined} className="mb-4">
            {state && !state.ok ? state.error.detail : null}
          </Alert>
        ) : null}
        {children}
      </FieldErrors.Provider>
    </form>
  );
}

/** Submit button of an {@link ActionForm}: spinner and no double submit while the action runs. */
export function SubmitButton({ children, ...props }: Omit<ButtonProps, "type" | "loading">) {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" loading={pending} {...props}>
      {children}
    </Button>
  );
}

/**
 * One-click action (approve, resend, revoke…) with an optional confirmation dialog. The action
 * receives a FormData so the same server action can back both buttons and forms.
 */
export function ActionButton<T>({
  action,
  fields,
  success,
  confirm,
  onSuccess,
  children,
  ...props
}: Omit<ButtonProps, "onClick" | "loading"> & {
  action: FormAction<T>;
  fields?: Record<string, string>;
  success?: string;
  onSuccess?: (result: Extract<ActionResult<T>, { ok: true }>) => void;
  confirm?: { title: ReactNode; description?: ReactNode; label: ReactNode; tone?: "primary" | "danger" };
}) {
  const t = useTranslations("common");
  const [pending, start] = useTransition();
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState(() => crypto.randomUUID());
  const run = () =>
    new Promise<void>((resolve) => {
      start(async () => {
        const form = new FormData();
        form.set("_idem", key);
        for (const [name, value] of Object.entries(fields ?? {})) form.set(name, value);
        const result = await action(form);
        report(result, success, "button");
        if (result.ok) {
          setKey(crypto.randomUUID());
          setOpen(false);
          onSuccess?.(result);
        }
        resolve();
      });
    });
  if (!confirm) {
    return (
      <Button {...props} loading={pending} onClick={() => void run()}>
        {children}
      </Button>
    );
  }
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={setOpen}
      trigger={<Button {...props}>{children}</Button>}
      title={confirm.title}
      description={confirm.description}
      confirmLabel={confirm.label}
      cancelLabel={t("cancel")}
      tone={confirm.tone ?? "primary"}
      loading={pending}
      onConfirm={run}
    />
  );
}

/** Calls `onChange` with the latest value after the person stops typing. */
export function useDebounced<T>(value: T, ms = 300): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return debounced;
}
