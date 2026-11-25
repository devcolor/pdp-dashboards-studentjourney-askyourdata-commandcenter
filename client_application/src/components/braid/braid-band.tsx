import "./braid.css";

/** One loop of the braid in SVG units; the strands are drawn four loops wide and slide by two, so the loop has no seam. */
const PERIOD = 600;
const DRAWN_WIDTH = PERIOD * 4;
const CENTER = 400;
const SPREAD = 46;
const STRAND_WIDTH = 30;
const STEP = 8;

/**
 * Three strands, a third of a turn apart. Each one sways side to side and moves toward and away from the viewer at
 * twice the rate, so wherever two cross, one is in front and the next crossing swaps: over, under, like a plait.
 * The strands are cut into short pieces and drawn back to front, each with a gap in the background color around it.
 * The gap has square ends so it never notches the piece next to it on the same strand.
 */
const pieces = [0, 1, 2]
  .flatMap((strand) =>
    Array.from({ length: DRAWN_WIDTH / STEP }, (_, i) => {
      const at = (x: number) => (x / PERIOD) * Math.PI * 2 + (strand * Math.PI * 2) / 3;
      const y = (x: number) => (CENTER + SPREAD * Math.sin(at(x))).toFixed(1);
      const x0 = i * STEP;
      const x1 = x0 + STEP;
      return { d: `M${x0},${y(x0)} L${x1},${y(x1)}`, depth: Math.sin(2 * at(x0 + STEP / 2)) };
    }),
  )
  .sort((a, b) => a.depth - b.depth);

/** Strands nearer the viewer are a little brighter, which gives the braid its roundness. */
const shade = (depth: number) =>
  `color-mix(in oklch, var(--foreground) ${Math.round(55 + depth * 45)}%, var(--background))`;

/**
 * A braid of three strands, woven over and under, as a faint band running the full width of the window. Place it
 * inside a `relative` box; it centers on that box and sits behind its content.
 */
export function BraidBand() {
  const top = CENTER - SPREAD - STRAND_WIDTH;
  const height = (SPREAD + STRAND_WIDTH) * 2;
  return (
    <svg
      aria-hidden
      className="pointer-events-none absolute top-1/2 left-1/2 -z-10 h-40 w-screen -translate-x-1/2 -translate-y-1/2 opacity-[0.09] sm:h-48"
      viewBox={`0 ${top} 1200 ${height}`}
      preserveAspectRatio="xMidYMid slice"
    >
      <g className="braid-slide">
        {pieces.map((piece) => (
          <g key={piece.d}>
            <path d={piece.d} stroke="var(--background)" strokeWidth={STRAND_WIDTH + 8} strokeLinecap="butt" />
            <path d={piece.d} stroke={shade(piece.depth)} strokeWidth={STRAND_WIDTH} strokeLinecap="round" />
          </g>
        ))}
      </g>
    </svg>
  );
}
