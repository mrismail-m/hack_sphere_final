import { useCallback, useEffect, useState } from 'react';
import { HeroSection } from '@/components/HeroSection';
import { ProblemSection } from '@/components/ProblemSection';
import { ArchitectureSection } from '@/components/ArchitectureSection';
import { CtaFooterSection } from '@/components/CtaFooterSection';
import { AppShell, type AppRoute } from '@/components/AppShell';
import { Board } from '@/pages/Board';
import Chat from '@/pages/Chat';
import { Decisions } from '@/pages/Decisions';
import { OrderDetail } from '@/pages/OrderDetail';
import { Stock } from '@/pages/Stock';
import { Summary } from '@/pages/Summary';
import { Trace } from '@/pages/Trace';
import { Data } from '@/pages/Data';
import { Health } from '@/pages/Health';
import { type SseEvent, useEventStream } from '@/lib/sse';

function normalizePath(pathname: string): string {
  if (pathname === '/' || pathname === '') return '/';
  return pathname.replace(/\/+$/, '');
}

export function App() {
  const [path, setPath] = useState<string>(() => normalizePath(window.location.pathname));
  const [lastEvent, setLastEvent] = useState<SseEvent | null>(null);

  const navigate = useCallback((next: AppRoute) => {
    const clean = normalizePath(next);
    if (clean !== window.location.pathname) {
      window.history.pushState({}, '', clean);
    }
    setPath(clean);
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, []);

  useEffect(() => {
    const onPop = () => setPath(normalizePath(window.location.pathname));
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const handleSse = useCallback((ev: SseEvent) => {
    setLastEvent(ev);
  }, []);

  const { connected } = useEventStream(handleSse);

  if (path === '/sim') return <Chat />;

  if (path === '/') {
    return (
      <main className="min-h-screen bg-white text-[#17191d] antialiased">
        <header className="fixed inset-x-0 top-3 z-40 px-4">
          <div className="mx-auto flex h-12 max-w-4xl items-center justify-between rounded-full border border-white/85 bg-white/65 px-5 shadow-[0_8px_30px_rgba(21,22,41,0.08)] backdrop-blur-xl">
            <a href="/" className="text-sm font-semibold tracking-tight text-[#17191d]">
              Grootiyana
            </a>
            <nav className="hidden items-center gap-6 text-xs font-medium text-[#626773] sm:flex">
              <a href="#problem" className="transition-colors hover:text-[#17191d]">
                Problem
              </a>
              <a href="#architecture" className="transition-colors hover:text-[#17191d]">
                Architecture
              </a>
              <button
                type="button"
                onClick={() => navigate('/board')}
                className="transition-colors hover:text-[#17191d]"
              >
                Dashboard
              </button>
            </nav>
            <button
              type="button"
              onClick={() => navigate('/board')}
              className="rounded-full border border-white/60 px-4 py-1.5 text-xs font-semibold shadow-xs transition-opacity hover:opacity-90"
              style={{
                background: 'linear-gradient(145deg, #f4ecff, #b8a5f4)',
                color: '#33294b',
              }}
            >
              Open Dashboard
            </button>
          </div>
        </header>
        <HeroSection onNavigate={() => navigate('/board')} />
        <ProblemSection />
        <ArchitectureSection />
        <CtaFooterSection onNavigate={() => navigate('/board')} />
      </main>
    );
  }

  let pageContent;
  if (path.startsWith('/orders/')) {
    const orderId = decodeURIComponent(path.slice('/orders/'.length));
    pageContent = <OrderDetail orderId={orderId} onNavigate={navigate} />;
  } else if (path === '/decisions') {
    pageContent = <Decisions onNavigate={navigate} lastEvent={lastEvent} />;
  } else if (path === '/stock') {
    pageContent = <Stock lastEvent={lastEvent} />;
  } else if (path === '/summary') {
    pageContent = <Summary />;
  } else if (path === '/trace') {
    pageContent = <Trace />;
  } else if (path === '/data') {
    pageContent = <Data />;
  } else if (path === '/health') {
    pageContent = <Health />;
  } else {
    pageContent = <Board onNavigate={navigate} lastEvent={lastEvent} />;
  }

  return (
    <AppShell
      currentPath={path}
      onNavigate={navigate}
      sseConnected={connected}
      lastEvent={lastEvent}
    >
      {pageContent}
    </AppShell>
  );
}

export default App;
