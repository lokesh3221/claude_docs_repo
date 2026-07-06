import React, { Suspense } from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, ThemeProvider } from '@/contexts';
import { AuthGuard, LoadingFallback } from '@/components';

const queryClient = new QueryClient();

const LoginPage = React.lazy(() => import('./pages/Login/LoginPage'));
const LandingPage = React.lazy(() => import('./pages/Landing/LandingPage'));
const TicketPage = React.lazy(() => import('./pages/Ticket/TicketPage'));
const ChatPage = React.lazy(() => import('./pages/Chat/ChatPage'));
const NotFoundPage = React.lazy(() => import('./pages/NotFound/NotFoundPage'));

const App = () => {
  return (
    <BrowserRouter>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <ThemeProvider>
            <Suspense fallback={<LoadingFallback />}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/" element={<AuthGuard><LandingPage /></AuthGuard>} />
                <Route path="/ticket" element={<AuthGuard><TicketPage /></AuthGuard>} />
                <Route path="/chat" element={<AuthGuard><ChatPage /></AuthGuard>} />
                <Route path="*" element={<NotFoundPage />} />
              </Routes>
            </Suspense>
          </ThemeProvider>
        </AuthProvider>
      </QueryClientProvider>
    </BrowserRouter>
  );
};

export default App;
