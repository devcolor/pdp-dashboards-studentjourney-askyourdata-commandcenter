import { Minus, Plus } from "lucide-react";

/** + while something is closed, − while it's open. */
export function ToggleIcon({ isOpen, className }: { isOpen: boolean; className?: string }) {
  const Icon = isOpen ? Minus : Plus;
  return <Icon className={className} aria-hidden />;
}
