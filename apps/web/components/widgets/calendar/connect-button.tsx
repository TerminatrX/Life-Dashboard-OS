import { Button } from "@/components/ui/button";
import { connectGoogle } from "./actions";

/** Submits to the server action that fetches Google's authorize URL. */
export function ConnectGoogleButton({ label }: { label: string }) {
  return (
    <form action={connectGoogle}>
      <Button type="submit" variant="outline" size="sm">
        {label}
      </Button>
    </form>
  );
}
