import { cn } from "@/lib/utils";

/** Keyboard affordance. Purely presentational — the binding lives in the
 * component that owns the shortcut. */
export function Kbd({ className, ...props }: React.HTMLAttributes<HTMLElement>) {
  return (
    <kbd
      className={cn(
        "rounded border border-border bg-secondary/60 px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground",
        className,
      )}
      {...props}
    />
  );
}
