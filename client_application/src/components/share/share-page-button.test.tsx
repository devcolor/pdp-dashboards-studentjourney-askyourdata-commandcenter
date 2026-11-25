import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";

import { ShareResult } from "@/components/share/share-page-button";

const REFUSAL = "Too few students to share: 10 or fewer match these filters.";
const link = { url: "https://kit.example/share/abc", expiresAt: "2026-12-25T00:00:00Z" };

describe("the Share sheet's result", () => {
  test("a refused share shows why, in place of a link", () => {
    const shown = renderToStaticMarkup(<ShareResult error={REFUSAL} link={link} />);

    expect(shown).toContain(REFUSAL);
    expect(shown).toContain('role="alert"');
    expect(shown).not.toContain(link.url);
  });

  test("a share that worked shows its link", () => {
    const shown = renderToStaticMarkup(<ShareResult error={null} link={link} />);

    expect(shown).toContain(link.url);
    expect(shown).not.toContain('role="alert"');
  });
});
