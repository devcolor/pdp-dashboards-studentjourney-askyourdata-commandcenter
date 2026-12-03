import { cn } from "@/lib/utils";

/** A card on a page: a rounded, bordered block with room inside, laid out top to bottom. */
export function Panel({ className, ...props }: React.ComponentProps<"section">) {
  return <section className={cn("flex flex-col gap-4 rounded-2xl border bg-card p-5 @xl:p-6", className)} {...props} />;
}
