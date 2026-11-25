/** Name, wording and logo used across the site. A copy of the kit changes them here. */

type Logo = {
  src: string;
  alt: string;
  width: number;
  height: number;
};

/**
 * A partner college on the cover. `code` is its Organization value in the data (EXAMPLE_B); `logo`, if a college adds
 * one, is its own mark, shown unchanged on a white plate so it reads in both themes. Without one, a neutral monogram.
 */
export type College = { code: string; name: string; place?: string; url?: string; logo?: Logo };

type Brand = {
  name: string;
  /** On the cover: the colleges, then the fellows who built it with their logo. */
  credits: { colleges: College[]; fellows: string[]; fellowsLogo: Logo };
  /** Footer: "{name} · made with ♥ by {madeBy}". Set to null to show the name alone. */
  madeBy: string | null;
  /** Top left of every page. Set to null to show the name instead. */
  logo: Logo | null;
};

export const brand: Brand = {
  name: "Braid",
  credits: {
    // Neither example college has a logo, so each gets a neutral monogram.
    colleges: [
      { code: "EXAMPLE_A", name: "Example College A" },
      { code: "EXAMPLE_B", name: "Example College B" },
    ],
    fellows: ["Mavryck", "Ope", "Farron", "Filmon"],
    fellowsLogo: { src: "/brand/devcolor-logo.png", alt: "dev/color Fellows", width: 358, height: 104 },
  },
  madeBy: "dev/color",
  logo: null,
};
