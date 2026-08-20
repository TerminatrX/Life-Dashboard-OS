"use client";

// The permanent interaction point: "Ask Jarvis anything…" (⌘/Ctrl + K).
//
// E2.5 ships the *shell* only. There is no LLM behind this yet, and the
// component refuses to pretend: free-text questions get an honest
// "not connected yet" state, while the palette itself is fully functional as
// a local navigator. E5 attaches the real agent by passing `onAsk` — no
// restructuring, and the honest state disappears on its own.
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { CornerDownLeft, Search, Sparkles } from "lucide-react";
import { Kbd } from "@/components/ui/kbd";
import { cn } from "@/lib/utils";
import { liveItems } from "./nav";

type Props = {
  /**
   * Supplied by E5 once the agent exists. While undefined, the bar is a local
   * command palette and says so.
   */
  onAsk?: (question: string) => void;
};

function isShortcut(event: KeyboardEvent): boolean {
  return (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k";
}

export function CommandBar({ onAsk }: Props) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [cursor, setCursor] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const restoreFocusTo = useRef<HTMLElement | null>(null);
  const listboxId = useId();

  const commands = useMemo(() => {
    const q = query.trim().toLowerCase();
    return liveItems()
      .map((item) => ({ label: `Go to ${item.label}`, href: item.href, icon: item.icon }))
      .filter((command) => !q || command.label.toLowerCase().includes(q));
  }, [query]);

  const close = useCallback(() => {
    setOpen(false);
    setQuery("");
    setCursor(0);
    restoreFocusTo.current?.focus();
  }, []);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (!isShortcut(event)) return;
      event.preventDefault();
      if (open) {
        close();
        return;
      }
      restoreFocusTo.current = document.activeElement as HTMLElement | null;
      setOpen(true);
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, close]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  function run(index: number) {
    const command = commands[index];
    if (!command) return;
    close();
    router.push(command.href);
  }

  function onInputKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Escape") {
      event.preventDefault();
      close();
      return;
    }
    if (event.key === "Tab") {
      // Only one focusable element in the dialog; keep focus inside it.
      event.preventDefault();
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (commands.length === 0) return;
      const delta = event.key === "ArrowDown" ? 1 : -1;
      setCursor((current) => (current + delta + commands.length) % commands.length);
      return;
    }
    if (event.key === "Enter") {
      event.preventDefault();
      if (commands.length > 0) {
        run(cursor);
      } else if (onAsk && query.trim()) {
        onAsk(query.trim());
        close();
      }
      // No agent and no matching command: the empty state below already
      // explains why nothing happened. Silently doing nothing is the honest
      // behaviour — better than a fake answer.
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={() => {
          restoreFocusTo.current = document.activeElement as HTMLElement | null;
          setOpen(true);
        }}
        className="flex h-9 w-full max-w-md items-center gap-2 rounded-md border border-border bg-card px-3 text-sm text-muted-foreground transition-colors hover:border-input hover:text-foreground"
      >
        <Sparkles aria-hidden className="size-4 text-accent" />
        <span className="flex-1 truncate text-left">Ask Jarvis anything…</span>
        <Kbd>⌘K</Kbd>
      </button>

      {open && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 p-4 pt-[12vh]"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) close();
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Ask Jarvis or jump to a page"
            className="w-full max-w-lg overflow-hidden rounded-lg border border-border bg-popover shadow-2xl"
          >
            <div className="flex items-center gap-2 border-b border-border px-3">
              <Search aria-hidden className="size-4 text-muted-foreground" />
              <input
                ref={inputRef}
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setCursor(0);
                }}
                onKeyDown={onInputKeyDown}
                role="combobox"
                aria-expanded="true"
                aria-controls={listboxId}
                aria-activedescendant={
                  commands.length > 0 ? `${listboxId}-option-${cursor}` : undefined
                }
                aria-label="Ask Jarvis anything"
                placeholder="Ask Jarvis anything…"
                className="h-11 flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
              />
              <Kbd>esc</Kbd>
            </div>

            <ul id={listboxId} role="listbox" aria-label="Commands" className="max-h-72 overflow-y-auto p-1.5">
              {commands.map((command, index) => {
                const Icon = command.icon;
                return (
                  <li
                    key={command.href}
                    id={`${listboxId}-option-${index}`}
                    role="option"
                    aria-selected={index === cursor}
                    onMouseEnter={() => setCursor(index)}
                    onClick={() => run(index)}
                    className={cn(
                      "flex cursor-pointer items-center gap-2.5 rounded-md px-2.5 py-2 text-sm",
                      index === cursor ? "bg-secondary text-foreground" : "text-muted-foreground",
                    )}
                  >
                    <Icon aria-hidden className="size-4" />
                    <span className="flex-1 truncate">{command.label}</span>
                    {index === cursor && (
                      <CornerDownLeft aria-hidden className="size-3.5 opacity-60" />
                    )}
                  </li>
                );
              })}
            </ul>

            {commands.length === 0 && (
              <p className="px-4 pb-4 text-xs text-muted-foreground" data-testid="jarvis-state">
                {onAsk
                  ? "Press Enter to ask Jarvis."
                  : "Jarvis can’t answer questions yet — the recommendation agent lands in E5. Until then this bar navigates the app."}
              </p>
            )}
          </div>
        </div>
      )}
    </>
  );
}
