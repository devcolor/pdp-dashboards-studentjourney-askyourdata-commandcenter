"use client";

import { MessageCircleQuestionMark } from "lucide-react";
import Link from "next/link";

import { ChartOptionsProvider } from "@/components/chart-options-provider";
import { ChartWorkbench } from "@/components/chart-studio/chart-workbench";
import { Button, buttonVariants } from "@/components/ui/button";
import { useChartStudio } from "@/hooks/use-chart-studio";
import { toSavedSpec } from "@/lib/chart-studio";
import { newInsightHref } from "@/lib/insight-builder";

/**
 * Analyst Workspace › Chart Studio: drag fields onto the chart's shelves, or click them; the server writes the chart's
 * query from them and it draws from the latest data as you go.
 */
export function ChartStudio() {
  return (
    <ChartOptionsProvider name="Chart Studio">
      <Studio />
    </ChartOptionsProvider>
  );
}

function Studio() {
  const studio = useChartStudio();
  // The Student Insight Builder opens with this chart in its boxes.
  const saved = toSavedSpec(studio.spec);

  return (
    <ChartWorkbench
      studio={studio}
      actions={
        <>
          {saved && (
            <Link href={newInsightHref(saved)} className={buttonVariants({ variant: "outline", size: "sm" })}>
              <MessageCircleQuestionMark aria-hidden />
              Save as insight
            </Link>
          )}
          <Button type="button" variant="ghost" size="sm" onClick={studio.clear}>
            Start over
          </Button>
        </>
      }
    />
  );
}
