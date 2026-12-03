import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { HelmetProvider } from "react-helmet-async";
import type React from "react";
import { renderToString } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";
import { HomePage } from "./pages/HomePage";

export function renderHome(): { html: string; head: string } {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        refetchOnWindowFocus: false,
        staleTime: 30_000
      },
      mutations: {
        retry: false
      }
    }
  });
  type HelmetContext = NonNullable<React.ComponentProps<typeof HelmetProvider>["context"]>;
  const helmetContext = {} as HelmetContext;

  const html = renderToString(
    <HelmetProvider context={helmetContext}>
      <QueryClientProvider client={queryClient}>
        <StaticRouter location="/">
          <HomePage />
        </StaticRouter>
      </QueryClientProvider>
    </HelmetProvider>
  );

  const helmet = helmetContext.helmet;
  if (!helmet) {
    throw new Error("React Helmet не сформировал метаданные главной страницы");
  }

  const head = [
    helmet.title.toString(),
    helmet.meta.toString(),
    helmet.link.toString(),
    helmet.script.toString()
  ].join("");

  return { html, head };
}
