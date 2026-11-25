import { cn } from "@/lib/utils";

/** A short message in a muted box: what just happened, or what to know about what's on screen. */
export function Notice({
  role = "status",
  className,
  children,
}: {
  role?: "status" | "alert" | "note";
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <p role={role} className={cn("rounded-xl bg-muted px-4 py-3 text-sm", className)}>
      {children}
    </p>
  );
}
