"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useCollege } from "@/hooks/use-college";
import { useMe } from "@/hooks/use-me";
import { startPage } from "@/lib/access";

/** Home: straight on to the person's start page (lib/access.ts `startPage`), once it's known who's signed in. */
export function StartPageRedirect() {
  const router = useRouter();
  const meState = useMe();
  const { college } = useCollege();
  const me = meState.status === "signed-in" ? meState.me : null;
  const known = meState.status !== "loading";

  useEffect(() => {
    if (known) router.replace(startPage(me, college));
  }, [known, me, college, router]);

  return (
    <p role="status" className="sr-only">
      Opening your start page…
    </p>
  );
}
