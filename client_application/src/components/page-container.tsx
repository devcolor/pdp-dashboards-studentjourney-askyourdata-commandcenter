import { cn } from "@/lib/utils";

/**
 * The width and padding of every page in the app frame. It is also a container-query root, so its contents adapt
 * to the space they actually have (narrower while the Ask panel is open) rather than to the window.
 */
export function PageContainer({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      className={cn("@container mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 pt-8 pb-28 sm:px-8", className)}
      {...props}
    />
  );
}
