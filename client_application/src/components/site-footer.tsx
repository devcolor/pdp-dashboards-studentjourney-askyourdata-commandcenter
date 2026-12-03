import { Wordmark } from "@/components/braid/wordmark";
import { LoveHeart } from "@/components/love-heart";
import { brand } from "@/content/brand";

export function SiteFooter() {
  return (
    <footer className="px-6 py-8 text-center text-xs text-muted-foreground sm:px-10">
      <Wordmark />
      {brand.madeBy && (
        <>
          {" "}
          · made with <LoveHeart /> by {brand.madeBy}
        </>
      )}
    </footer>
  );
}
