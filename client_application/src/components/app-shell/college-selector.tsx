"use client";

import { School } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";

import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { type CollegeCode, colleges, isCollegeCode } from "@/content/colleges";
import { useCollege } from "@/hooks/use-college";
import { toQuerySuffix } from "@/lib/filters";

const ADDRESS_KEY = "organization";
const items = colleges.map((each) => ({ value: each.code, label: each.name }));

/**
 * The one place to choose a college for the whole app, in the top bar beside the Ask panel and theme toggles. Its
 * dashed outline marks it as a developer control: there's no sign-in yet to say which college someone is from, so
 * anyone can switch. Shared pages are outside the app shell, so they keep the college they were shared with.
 */
export function CollegeSelector() {
  const router = useRouter();
  const pathname = usePathname();
  const { college, setCollege } = useCollege();

  function choose(next: CollegeCode) {
    setCollege(next);
    // Keep the address in step, so the address and the choice never disagree. Read on the change, not while
    // rendering: the shell renders ahead of time, before any address is known.
    const query = new URLSearchParams(window.location.search);
    if (query.has(ADDRESS_KEY)) {
      query.set(ADDRESS_KEY, next);
      router.replace(`${pathname}${toQuerySuffix(query.toString())}`, { scroll: false });
    }
  }

  // Until the browser's remembered choice is read, a placeholder of the same size, so the top bar doesn't shift.
  if (college === null) return <div aria-hidden className="h-8 w-40" />;
  return (
    <Select items={items} value={college} onValueChange={(value) => isCollegeCode(value) && choose(value)}>
      <SelectTrigger
        aria-label="College (developer view)"
        title="College: the whole app shows this college (developer view, until sign-in)"
        className="w-40 border-dashed border-muted-foreground/50"
      >
        <School className="text-muted-foreground" aria-hidden />
        <SelectValue />
      </SelectTrigger>
      <SelectContent align="end" className="w-auto min-w-(--anchor-width)">
        {items.map((item) => (
          <SelectItem key={item.value} value={item.value}>
            {item.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
