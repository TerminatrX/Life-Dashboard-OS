"use client";

// Flow 3 (docs/mvp.md): task capture in ≤10 seconds. Title is the only
// required field; the form resets after submit so the next capture is
// immediate. The action prop is the server action (injected for testability).
import { useRef } from "react";

type Props = {
  action: (formData: FormData) => Promise<void>;
};

export function QuickAdd({ action }: Props) {
  const formRef = useRef<HTMLFormElement>(null);

  return (
    <form
      ref={formRef}
      action={async (formData) => {
        await action(formData);
        formRef.current?.reset();
      }}
      className="flex flex-wrap items-center gap-2"
    >
      <input
        name="title"
        required
        placeholder="Add a task…"
        aria-label="Task title"
        className="min-w-0 flex-1 rounded-md border px-3 py-1.5 text-sm"
      />
      <input
        type="date"
        name="due"
        aria-label="Due date"
        className="rounded-md border px-2 py-1.5 text-sm opacity-80"
      />
      <select
        name="priority"
        defaultValue="medium"
        aria-label="Priority"
        className="rounded-md border px-2 py-1.5 text-sm opacity-80"
      >
        <option value="low">low</option>
        <option value="medium">medium</option>
        <option value="high">high</option>
      </select>
      <button
        type="submit"
        className="rounded-md border px-3 py-1.5 text-sm font-medium hover:bg-black/5 dark:hover:bg-white/10"
      >
        Add
      </button>
    </form>
  );
}
