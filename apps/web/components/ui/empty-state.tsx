import { cn } from "@/lib/utils";

/**
 * The honest-absence primitive. Used wherever a surface has no data *yet* —
 * never to fake data that does not exist. `hint` says what would fill it.
 */
export function EmptyState({
  title,
  hint,
  className,
  children,
}: {
  title: string;
  hint?: React.ReactNode;
  className?: string;
  children?: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "rounded-md border border-dashed border-border px-4 py-6 text-center",
        className,
      )}
    >
      <p className="text-sm text-foreground/80">{title}</p>
      {hint && <p className="mx-auto mt-1 max-w-sm text-xs text-muted-foreground">{hint}</p>}
      {children && <div className="mt-3 flex justify-center">{children}</div>}
    </div>
  );
}
