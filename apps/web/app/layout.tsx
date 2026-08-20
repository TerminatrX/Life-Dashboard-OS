import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";
import { clerkEnabled } from "@/lib/auth-mode";
import "./globals.css";

export const metadata: Metadata = {
  title: "Life Dashboard OS",
  description: "What should I focus on today?",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const shell = (
    // Dark-first by commitment, not by toggle: `color-scheme` tells the
    // browser to render form controls and scrollbars dark too.
    <html lang="en" style={{ colorScheme: "dark" }}>
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
  // Local mode has no Clerk context at all — no keys, no network calls.
  return clerkEnabled() ? <ClerkProvider>{shell}</ClerkProvider> : shell;
}
