import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
// Self-hosted fonts (latin subset, font-display: swap): Inter for all UI, Instrument Serif italic for two lines only.
import '@fontsource/inter/latin-400.css';
import '@fontsource/inter/latin-500.css';
import '@fontsource/inter/latin-600.css';
import '@fontsource/instrument-serif/latin-400-italic.css';
import './styles/tokens.css';
import './styles/global.css';
import { App } from './App';
import { PersonaProvider } from './persona/PersonaContext';
import { ToastProvider } from './components/ui';
import { Background } from './components/Background';
import { shouldLandOnTour } from './tour/firstVisit';

// A first-time visitor to the demo opens on the guided tour (decided before render, without waiting for the API).
if (shouldLandOnTour(window.location.pathname)) window.history.replaceState(null, '', '/tour');

const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1, staleTime: 5_000 } },
});

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Background />
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <ToastProvider>
          <PersonaProvider>
            <App />
          </PersonaProvider>
        </ToastProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
