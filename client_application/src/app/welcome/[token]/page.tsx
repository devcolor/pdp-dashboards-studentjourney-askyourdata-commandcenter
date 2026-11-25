import type { Metadata } from "next";
import { Suspense } from "react";

import { SetPassword } from "@/components/command-center/set-password";

export const metadata: Metadata = { title: "Set your password", robots: { index: false } };

/**
 * Where an invite or reset link opens: outside the app shell, for someone who can't sign in yet. The token is the
 * only key, and it works once.
 */
export default function WelcomePage({ params }: { params: Promise<{ token: string }> }) {
  // The token is only known at request time, so it's read inside the boundary.
  return (
    <Suspense>
      <SetPasswordForToken params={params} />
    </Suspense>
  );
}

async function SetPasswordForToken({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  return <SetPassword token={token} />;
}
