import { Eyebrow } from "@/components/eyebrow";

type PageHeaderProps = {
  title: string;
  description?: string;
  eyebrow?: string;
  /** Beside the title, e.g. an "Under construction" pill. */
  badge?: React.ReactNode;
  /** At the top right, e.g. a button. It wraps below the title on narrow screens. */
  action?: React.ReactNode;
};

/** A page's optional eyebrow, title (with an optional badge) and one-line description, with an optional action beside them. */
export function PageHeader({ title, description, eyebrow, badge, action }: PageHeaderProps) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div className="flex max-w-2xl flex-col gap-2">
        {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-3xl font-semibold tracking-tight @xl:text-4xl">{title}</h1>
          {badge}
        </div>
        {description && <p className="text-muted-foreground">{description}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </header>
  );
}
