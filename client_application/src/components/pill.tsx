import { cn } from "@/lib/utils";

const pillVariantClasses = {
  outline: "border text-muted-foreground",
  solid: "bg-foreground font-medium text-background",
} as const;

type PillProps = {
  children: React.ReactNode;
  variant?: keyof typeof pillVariantClasses;
  className?: string;
};

/** A small rounded label: "Synthetic data", "Showing: All students". */
export function Pill({ children, variant = "outline", className }: PillProps) {
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center gap-1 rounded-full px-2.5 py-0.5 text-xs",
        pillVariantClasses[variant],
        className,
      )}
    >
      {children}
    </span>
  );
}
