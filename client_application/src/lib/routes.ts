/** Every page address the client links to, so a renamed page is changed in one place. */
export const routes = {
  home: "/",
  landing: "/landing",
  signIn: "/sign-in",
  askme: "/askme",
  askmeWithAi: "/askme-with-ai",
  askmeTopInsights: "/askme/top-insights",
  sandbox: "/sandbox",
  sandboxApiRequests: "/sandbox/api-requests",
  sandboxKnowledgeLibrary: "/sandbox/knowledge-library",
  sandboxGuide: (slug: string) => `/sandbox/knowledge-library/${slug}`,
} as const;
