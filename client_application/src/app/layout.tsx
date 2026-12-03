import type { Metadata } from "next";
import { Inter } from "next/font/google";

import { ThemeProvider } from "@/components/theme-provider";
import { TooltipProvider } from "@/components/ui/tooltip";
import { brand } from "@/content/brand";
import { cn } from "@/lib/utils";

import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });

export const metadata: Metadata = {
  // Pages set only their own title, e.g. "Sandbox", which becomes "Sandbox · Braid".
  title: { default: brand.name, template: `%s · ${brand.name}` },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // next-themes sets the theme class on <html> before React hydrates.
    <html lang="en" className={cn("font-sans antialiased", inter.variable)} suppressHydrationWarning>
      {/* Printed (Save as PDF) on plain white, even in dark mode with Chrome's "Background graphics" ticked, so the
          page margins don't print as black bars. */}
      <body className="print:bg-white">
        <ThemeProvider>
          <TooltipProvider>{children}</TooltipProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
