import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { HelmetProvider } from "react-helmet-async";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { BookingPage } from "./pages/BookingPage";
import { CancelBookingPage } from "./pages/CancelBookingPage";
import { HomePage } from "./pages/HomePage";
import { PrivacyPage } from "./pages/PrivacyPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 30_000
    },
    mutations: {
      retry: false
    }
  }
});

function NotFoundPage() {
  return (
    <main className="not-found-page">
      <span className="eyebrow">AQUASPA / 404</span>
      <h1>Эта страница <em>не найдена</em></h1>
      <p>Возможно, ссылка устарела или адрес указан неверно.</p>
      <a className="button button-primary" href="/">Вернуться на главную</a>
    </main>
  );
}

export function App() {
  return (
    <HelmetProvider>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/booking" element={<BookingPage />} />
            <Route path="/booking/cancel" element={<CancelBookingPage />} />
            <Route path="/privacy" element={<PrivacyPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </BrowserRouter>
      </QueryClientProvider>
    </HelmetProvider>
  );
}
