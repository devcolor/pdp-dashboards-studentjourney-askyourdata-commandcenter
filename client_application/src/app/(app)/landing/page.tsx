import type { Metadata } from "next";

import { StartPageRedirect } from "@/components/app-shell/start-page-redirect";

export const metadata: Metadata = { title: "Home" };

/**
 * /landing (Home): no page of its own. It sends each person on to their start page: their role's page, or Student
 * Overview for a SuperAdmin or someone with several roles. The cover's Enter, sign-in and the sidebar's Home lead here.
 */
export default function LandingPage() {
  return <StartPageRedirect />;
}
