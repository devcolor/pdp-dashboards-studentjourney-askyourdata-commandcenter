import Image from "next/image";

import { LoveHeart } from "@/components/love-heart";
import { brand } from "@/content/brand";
import { cn } from "@/lib/utils";

/** "Made with ♥ by" and the dev/color logo, on the cover and the sign-in pages. */
export function MadeWithLove({ className }: { className?: string }) {
  const { fellowsLogo } = brand.credits;
  return (
    <p className={cn("flex items-center gap-2 text-xs text-muted-foreground", className)}>
      Made with <LoveHeart className="size-3.5" /> by
      {/* The logo artwork has a black background, so it sits in a black badge in both themes. */}
      <span className="rounded-md bg-black px-2 py-1">
        <Image
          src={fellowsLogo.src}
          alt={fellowsLogo.alt}
          width={fellowsLogo.width}
          height={fellowsLogo.height}
          className="h-7 w-auto"
        />
      </span>
    </p>
  );
}
