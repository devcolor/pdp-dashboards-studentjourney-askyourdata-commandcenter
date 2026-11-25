import type { Metadata } from "next";

import { ExternalLink } from "@/components/external-link";
import { PageIntro } from "@/components/page-intro";
import { ApiExplorer } from "@/components/sandbox/api-explorer";
import { SectionHeading } from "@/components/section-heading";
import { env } from "@/lib/env";

export const metadata: Metadata = {
  title: "API Requests",
  description: "Requests to the server application, and what comes back.",
};

export default function ApiRequestsPage() {
  return (
    <>
      <PageIntro eyebrow="Sandbox" title="Client and server, working together.">
        Every request below goes to the running server, with synthetic data.
      </PageIntro>

      <section id="api" aria-labelledby="api-heading" className="flex scroll-mt-8 flex-col gap-6">
        <SectionHeading id="api-heading" title="Try the API">
          <p className="text-muted-foreground">
            Open the list to see the requests each page of the app makes to the server. Pick one and try it here. Errors
            are part of the demo: the API answers each one in the same readable shape.
          </p>
          <p className="text-sm text-muted-foreground">
            These are real endpoints of the Server Application (FastAPI).
            {env.apiDocsUrl && (
              <>
                {" "}
                See every endpoint in the{" "}
                <ExternalLink href={env.apiDocsUrl} variant="inline">
                  API docs (Swagger)
                </ExternalLink>
                .
              </>
            )}
          </p>
        </SectionHeading>
        <ApiExplorer />
      </section>
    </>
  );
}
