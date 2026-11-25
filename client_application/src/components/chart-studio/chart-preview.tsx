"use client";

import { ColumnsChart } from "@/components/dashboard/columns-chart";
import { PieChart } from "@/components/dashboard/pie-chart";
import { DataTable, type DataTableColumn } from "@/components/data-table";
import { BarList } from "@/components/charts/bar-list";
import { StackedBarChart } from "@/components/charts/stacked-bar-chart";
import { TrendChart } from "@/components/charts/trend-chart";
import { useChartOptions } from "@/hooks/use-chart-options";
import { type ChartRow, type ChartSeries, toChartRows } from "@/lib/charts";
import { formatValue } from "@/lib/chart-studio";
import type { ChartKind, ChartResult } from "@/services/charts";

/** A server's chart as the charts draw it: one row per x, a key per series. */
type BuiltChart = { rows: ChartRow[]; series: ChartSeries[]; result: ChartResult };

/** The chart, its notes, and the numbers and query behind it. */
export function ChartView({ result, kind }: { result: ChartResult; kind: ChartKind }) {
  return (
    <div className="flex flex-col gap-5">
      <ChartFigure result={result} kind={kind} />
      <ChartDetails result={result} kind={kind} />
    </div>
  );
}

function buildChart(result: ChartResult): BuiltChart {
  return { ...toChartRows(result.series, result.rows), result };
}

/** The chart and what to know reading it. */
export function ChartFigure({ result, kind }: { result: ChartResult; kind: ChartKind }) {
  const chart = buildChart(result);
  if (chart.rows.length === 0)
    return (
      <p className="rounded-xl border border-dashed p-8 text-center text-sm text-muted-foreground">
        No students match this chart.
      </p>
    );
  return (
    <div className="flex flex-col gap-5">
      <ChartBody chart={chart} kind={kind} />
      <ChartNotes chart={chart} kind={kind} />
    </div>
  );
}

/** The numbers behind a chart that isn't a line, and the query the server ran. */
export function ChartDetails({ result, kind }: { result: ChartResult; kind: ChartKind }) {
  const chart = buildChart(result);
  return (
    <div className="flex flex-col gap-2">
      {kind !== "line" && chart.rows.length > 0 && (
        <details className="group">
          <summary className="cursor-pointer text-sm text-muted-foreground hover:text-foreground">
            See the numbers
          </summary>
          <NumbersTable chart={chart} />
        </details>
      )}
      <details>
        <summary className="cursor-pointer text-sm text-muted-foreground hover:text-foreground">Show query</summary>
        <pre className="mt-2 overflow-x-auto rounded-xl bg-muted p-4 font-mono text-xs">{result.sql}</pre>
      </details>
    </div>
  );
}

function ChartBody({ chart, kind }: { chart: BuiltChart; kind: ChartKind }) {
  const { max_pie_slices: maxPieSlices, min_group_size: minGroupSize } = useChartOptions();
  const { unit } = chart.result;
  const [first] = chart.series;
  const valueOf = (row: ChartRow) => (typeof row[first.key] === "number" ? (row[first.key] as number) : null);

  if (kind === "pie" && chart.rows.length <= maxPieSlices) {
    const slices = chart.rows.flatMap((row, slot) => {
      const value = valueOf(row);
      return value === null ? [] : [{ label: String(row.x), value, display: formatValue(value, unit), slot }];
    });
    return <PieChart slices={slices} />;
  }

  if (kind === "line") {
    return <TrendChart rows={chart.rows} xKey="x" series={chart.series} unit={unit === "%" ? "%" : ""} />;
  }

  if (kind === "stacked") {
    const rows = chart.rows.map((row) =>
      Object.fromEntries(Object.entries(row).map(([key, value]) => [key, value ?? 0])),
    ) as Record<string, string | number>[];
    return <StackedBarChart rows={rows} categoryKey="x" series={chart.series} />;
  }

  if (kind === "bars" || kind === "pie") {
    const values = chart.rows.map(valueOf);
    const items = chart.rows
      .map((row, index) => ({
        label: String(row.x),
        value: values[index],
        display: formatValue(values[index], unit),
        note: values[index] === null ? `fewer than ${minGroupSize} students` : undefined,
      }))
      .sort((a, b) => (b.value ?? -1) - (a.value ?? -1));
    const max = unit === "%" ? 100 : Math.max(1, ...values.map((value) => value ?? 0));
    return <BarList items={items} max={max} />;
  }

  return <ColumnsChart rows={chart.rows} xKey="x" series={chart.series} />;
}

/** What to know reading the chart: what's left out and why, then the server's notes and definitions. */
function ChartNotes({ chart, kind }: { chart: BuiltChart; kind: ChartKind }) {
  const options = useChartOptions();
  const { hidden_count: hidden, left_out_groups: leftOut, notes: serverNotes } = chart.result;
  const notes: string[] = [];
  if (hidden > 0)
    notes.push(
      `${hidden} ${hidden === 1 ? "value is" : "values are"} left out: fewer than ${options.min_group_size} students.`,
    );
  if (kind === "pie" && chart.rows.length > options.max_pie_slices)
    notes.push(
      `A pie stays readable up to ${options.max_pie_slices} slices, so these ${chart.rows.length} groups are shown as bars.`,
    );
  if (leftOut.length > 0)
    notes.push(`Showing the ${chart.series.length} largest groups. Not shown: ${leftOut.join(", ")}.`);

  return (
    <ul className="flex flex-col gap-1 text-xs text-muted-foreground">
      {[...notes, ...serverNotes].map((line) => (
        <li key={line}>{line}</li>
      ))}
    </ul>
  );
}

function NumbersTable({ chart }: { chart: BuiltChart }) {
  const { unit, x_label: acrossLabel } = chart.result;
  const columns: DataTableColumn<ChartRow>[] = [
    { id: "x", label: acrossLabel, renderCell: (row) => String(row.x) },
    ...chart.series.map((series): DataTableColumn<ChartRow> => ({
      id: series.key,
      label: series.label,
      isNumber: true,
      renderCell: (row) => formatValue(row[series.key], unit),
    })),
  ];
  return <DataTable columns={columns} rows={chart.rows} density="compact" className="mt-2" />;
}
