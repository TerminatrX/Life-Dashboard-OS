"use client";

// Flow 3 (docs/mvp.md): task capture in ≤10 seconds. Title is the only
// required field; the form resets after submit so the next capture is
// immediate. The action prop is the server action (injected for testability).
//
// `compact` is the shell's quick-capture affordance (title only, always
// visible in the top bar). It posts through the same E4 action as the full
// form — no parallel capture path to throw away when natural-language
// extraction arrives.
import { useRef } from "react";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";

type Props = {
  action: (formData: FormData) => Promise<void>;
  compact?: boolean;
};

const FIELD =
  "min-w-0 rounded-md border border-input bg-card px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring";

export function QuickAdd({ action, compact = false }: Props) {
  const formRef = useRef<HTMLFormElement>(null);

  return (
    <form
      ref={formRef}
      action={async (formData) => {
        await action(formData);
        formRef.current?.reset();
      }}
      className={compact ? "flex items-center gap-2" : "flex flex-wrap items-center gap-2"}
    >
      <input
        name="title"
        required
        placeholder={compact ? "Quick capture…" : "Add a task…"}
        aria-label="Task title"
        className={`${FIELD} flex-1`}
      />
      {!compact && (
        <>
          <input type="date" name="due" aria-label="Due date" className={FIELD} />
          <select name="priority" defaultValue="medium" aria-label="Priority" className={FIELD}>
            <option value="low">low</option>
            <option value="medium">medium</option>
            <option value="high">high</option>
          </select>
        </>
      )}
      <Button type="submit" size={compact ? "icon" : "default"} variant="secondary">
        {compact ? <Plus aria-hidden /> : "Add"}
        {compact && <span className="sr-only">Add</span>}
      </Button>
    </form>
  );
}
