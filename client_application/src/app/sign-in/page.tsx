import type { Metadata } from "next";
import { Suspense } from "react";

import { SignInForm } from "@/components/auth/sign-in-form";

export const metadata: Metadata = { title: "Sign in", robots: { index: false } };

/**
 * Where people sign in: outside the app shell, like /welcome. `?next=` is the page to go back to afterwards, and
 * `?signed_out=1` says they just signed out.
 */
export default function SignInPage() {
  // The form reads the URL's query, which is only known at request time, so it's inside the boundary.
  return (
    <Suspense>
      <SignInForm />
    </Suspense>
  );
}
