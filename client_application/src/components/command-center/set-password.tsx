"use client";

import { CircleCheck, Link2Off } from "lucide-react";
import Link from "next/link";
import { type FormEvent, useCallback, useId, useState } from "react";

import { formatMoment, PasswordRule, RoleList } from "@/components/command-center/shared";
import { AuthFrame } from "@/components/auth/auth-frame";
import { Wordmark } from "@/components/braid/wordmark";
import { EmptyState } from "@/components/empty-state";
import { LoadError } from "@/components/load-error";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useApiResource } from "@/hooks/use-api-resource";
import { ApiError } from "@/lib/api-client";
import { describeError } from "@/lib/errors";
import { routes } from "@/lib/routes";
import { type AccessLinkPreview, fetchAccessLink, passwordRules, setPasswordWithLink } from "@/services/command-center";

const LINK_GONE = {
  title: "This link doesn't work anymore",
  description: (
    <>
      It was used, cancelled, or has expired. Contact your <Wordmark /> administrator at your school for a new one.
    </>
  ),
};

/** /welcome/<token>: who the link is for and a password to set, or why it can't be used. */
export function SetPassword({ token }: { token: string }) {
  const load = useCallback(() => fetchAccessLink(token), [token]);
  const { resource, retry } = useApiResource(load);
  const [isSet, setIsSet] = useState(false);
  const [isGone, setIsGone] = useState(false);

  return (
    <AuthFrame>
      {resource.status === "loading" && <Skeleton className="h-96 w-full rounded-2xl" aria-busy aria-label="Loading" />}
      {resource.status === "error" &&
        (resource.httpStatus === 404 ? (
          <EmptyState icon={Link2Off} {...LINK_GONE} />
        ) : (
          <LoadError title="This link couldn't load." message={resource.message} onRetry={retry} />
        ))}
      {resource.status === "success" &&
        (isSet ? (
          <EmptyState
            icon={CircleCheck}
            title="Your password is set"
            description={`Sign in with ${resource.data.email} and your new password. This link won't work again.`}
          >
            <Link href={routes.signIn} className={buttonVariants({ size: "lg" })}>
              Sign in
            </Link>
          </EmptyState>
        ) : isGone ? (
          <EmptyState icon={Link2Off} {...LINK_GONE} />
        ) : (
          <PasswordForm
            token={token}
            link={resource.data}
            onSet={() => setIsSet(true)}
            onGone={() => setIsGone(true)}
          />
        ))}
    </AuthFrame>
  );
}

function PasswordForm({
  token,
  link,
  onSet,
  onGone,
}: {
  token: string;
  link: AccessLinkPreview;
  onSet: () => void;
  onGone: () => void;
}) {
  const id = useId();
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isInvite = link.kind === "invite";
  const firstName = link.name.split(" ")[0];
  const results = passwordRules.map((rule) => ({
    label: rule.label,
    passes: rule.passes(password),
  }));
  const matches = password.length > 0 && password === again;
  const canSubmit = results.every((rule) => rule.passes) && matches && !busy;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await setPasswordWithLink(token, password);
      onSet();
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 404) return onGone();
      setError(describeError(caught, "Your password couldn't be saved."));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-5 rounded-2xl border bg-card p-6 shadow-sm">
      <div className="flex flex-col gap-2">
        <h1 className="text-xl font-semibold tracking-tight">
          {isInvite ? `Welcome, ${firstName}` : `Reset your password, ${firstName}`}
        </h1>
        <p className="text-sm text-muted-foreground">
          {isInvite
            ? "You've been invited. You'll sign in with your email; choose a password to finish setting up."
            : "Choose a new password. Your current one keeps working until you save this one."}
        </p>
        <RoleList roles={link.roles} />
      </div>

      <div className="flex flex-col gap-2">
        <label htmlFor={`${id}-email`} className="text-sm font-medium">
          Email (your sign-in)
        </label>
        <Input
          id={`${id}-email`}
          type="email"
          autoComplete="username"
          value={link.email}
          readOnly
          className="h-10 bg-muted"
        />
      </div>
      <div className="flex flex-col gap-2">
        <label htmlFor={`${id}-password`} className="text-sm font-medium">
          {isInvite ? "Password" : "New password"}
        </label>
        <Input
          id={`${id}-password`}
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          aria-describedby={`${id}-rules`}
          className="h-10"
        />
        <ul id={`${id}-rules`} className="flex flex-col gap-1 text-xs">
          {results.map((rule) => (
            <PasswordRule key={rule.label} label={rule.label} passes={rule.passes} />
          ))}
        </ul>
      </div>
      <div className="flex flex-col gap-2">
        <label htmlFor={`${id}-again`} className="text-sm font-medium">
          Password again
        </label>
        <Input
          id={`${id}-again`}
          type="password"
          autoComplete="new-password"
          value={again}
          onChange={(event) => setAgain(event.target.value)}
          className="h-10"
        />
        {again.length > 0 && (
          <ul className="text-xs">
            <PasswordRule label="Both passwords match" passes={matches} />
          </ul>
        )}
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <Button type="submit" size="lg" disabled={!canSubmit}>
        {busy ? "Saving…" : isInvite ? "Set up my account" : "Save new password"}
      </Button>
      <p className="text-xs text-muted-foreground">This link stops working {formatMoment(link.expires_at)}.</p>
    </form>
  );
}
