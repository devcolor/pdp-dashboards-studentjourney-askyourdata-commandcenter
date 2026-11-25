"use client";

import { useSearchParams } from "next/navigation";
import { type FormEvent, useId, useState } from "react";

import { AuthFrame } from "@/components/auth/auth-frame";
import { Wordmark } from "@/components/braid/wordmark";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { forgetAskedQuestions } from "@/lib/asked-questions";
import { describeError } from "@/lib/errors";
import { pageAfterSignIn } from "@/lib/sign-in";
import { signIn } from "@/services/auth";

/** /sign-in: an email and password. The server says whether they match, and why not. */
export function SignInForm() {
  const id = useId();
  const searchParams = useSearchParams();
  const next = pageAfterSignIn(searchParams.get("next"));
  const justSignedOut = searchParams.get("signed_out") === "1";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(email, password);
      // Ask's questions on this browser may be someone else's.
      forgetAskedQuestions();
      // A full page load, not router.replace: Next.js keeps pages it leaves alive but hidden (React Activity), so this
      // form would stay "Signing in…" with the password in it, and come back like that after signing out.
      window.location.replace(next);
    } catch (caught) {
      setError(describeError(caught, "Signing in didn't work."));
      setBusy(false);
    }
  }

  return (
    <AuthFrame>
      <form onSubmit={submit} className="flex flex-col gap-5 rounded-2xl border bg-card p-6 shadow-sm">
        <div className="flex flex-col gap-2">
          <h1 className="text-xl font-semibold tracking-tight">Sign in</h1>
          <p className="text-sm text-muted-foreground">
            With your email and the password you set from your invite link.
          </p>
        </div>
        {justSignedOut && (
          <p role="status" className="rounded-lg bg-muted px-3 py-2 text-sm">
            You&rsquo;re signed out.
          </p>
        )}
        <div className="flex flex-col gap-2">
          <label htmlFor={`${id}-email`} className="text-sm font-medium">
            Email
          </label>
          <Input
            id={`${id}-email`}
            type="email"
            autoComplete="username"
            required
            autoFocus
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="h-10"
          />
        </div>
        <div className="flex flex-col gap-2">
          <label htmlFor={`${id}-password`} className="text-sm font-medium">
            Password
          </label>
          <Input
            id={`${id}-password`}
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="h-10"
          />
        </div>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <Button type="submit" size="lg" disabled={busy || !email || !password}>
          {busy ? "Signing in…" : "Sign in"}
        </Button>
        <p className="text-xs text-muted-foreground">
          Forgot your password or need access? Contact your <Wordmark /> administrator at your school.
        </p>
      </form>
    </AuthFrame>
  );
}
