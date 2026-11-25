import { cardSurfaceClasses } from "@/lib/surfaces";
import { cn } from "@/lib/utils";

/** A titled card holding one chart on a dashboard. */
export function DashboardCard({
  title,
  children,
  className,
}: {
  title: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section
      className={cn(
        cardSurfaceClasses,
        "flex min-w-0 flex-col gap-5 p-5 @xl:p-6 group-data-[sheet]/report:gap-3 group-data-[sheet]/report:p-4",
        className,
      )}
    >
      <h2 className="font-medium group-data-[sheet]/report:text-sm">{title}</h2>
      {children}
    </section>
  );
}
