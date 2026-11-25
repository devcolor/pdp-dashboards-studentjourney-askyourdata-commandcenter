"use client";

import { tabClassName, tabTrackClassName } from "@/components/tab-bar";

/** Pick one of a few options, in the same rounded track as the tab bar: chart type, college. */
export function SegmentedControl<Value extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly { id: Value; label: string }[];
  value: Value;
  onChange: (value: Value) => void;
}) {
  return (
    <div className="-mx-4 overflow-x-auto px-4 @xl:mx-0 @xl:px-0">
      <div role="radiogroup" aria-label={label} className={tabTrackClassName}>
        {options.map((option) => (
          <button
            key={option.id}
            type="button"
            role="radio"
            aria-checked={option.id === value}
            className={tabClassName(option.id === value)}
            onClick={() => onChange(option.id)}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}
