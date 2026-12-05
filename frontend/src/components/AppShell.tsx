import { type ReactNode, useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  Database,
  HeartPulse,
  LayoutGrid,
  MessageCircle,
  LogOut,
  Package,
  ShieldAlert,
} from 'lucide-react';
import { ownerApi } from '@/lib/api';
import { type SseEvent } from '@/lib/sse';
import { LowStockBanner } from '@/components/LowStockBanner';

export type AppRoute =
  | '/'
  | '/board'
  | '/sim'
  | '/decisions'
  | '/stock'
  | '/summary'
  | '/trace'
  | '/data'
  | '/health'
  | `/orders/${string}`;

interface AppShellProps {
  currentPath: string;
  onNavigate: (path: AppRoute) => void;
  sseConnected: boolean;
  lastEvent: SseEvent | null;
  children: ReactNode;
}

const OPERATIONS_NAV: Array<{ path: AppRoute; label: string; icon: typeof LayoutGrid }> = [
  { path: '/board', label: 'Board', icon: LayoutGrid },
  { path: '/sim', label: 'Simulator', icon: MessageCircle },
  { path: '/decisions', label: 'Decisions', icon: ShieldAlert },
  { path: '/stock', label: 'Stock', icon: Package },
  { path: '/summary', label: 'Summary', icon: BarChart3 },
];

const SYSTEM_NAV: Array<{ path: AppRoute; label: string; icon: typeof Activity }> = [
  { path: '/trace', label: 'Trace', icon: Activity },
  { path: '/data', label: 'Data', icon: Database },
  { path: '/health', label: 'Health', icon: HeartPulse },
];

export function AppShell({
  currentPath,
  onNavigate,
  lastEvent,
  children,
}: AppShellProps) {
  const [openDecisions, setOpenDecisions] = useState(0);
  const [lowStockAlert, setLowStockAlert] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadMeta = () => {
      ownerApi
        .listDecisions('open')
        .then((res) => {
          if (active) setOpenDecisions(res.decisions.length);
        })
        .catch(() => {});
    };
    loadMeta();
    const timer = window.setInterval(loadMeta, 15000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [lastEvent]);

  useEffect(() => {
    if (!lastEvent) return;
    if (lastEvent.type === 'low_stock') {
      const name = String(lastEvent.payload.name || lastEvent.payload.sku || 'Item');
      setLowStockAlert(`Low stock alert: ${name}`);
    }
  }, [lastEvent]);

  const isActive = (path: string) =>
    currentPath === path || (path === '/board' && currentPath.startsWith('/orders/'));

  return (
    <div className="flex min-h-screen w-full flex-col bg-white text-[#17191d]">
      {/* Top Bar */}
      <header className="relative flex h-12 shrink-0 items-center justify-between border-b border-[#e8e8ea] bg-[#f3f3f1]/90 px-4">
        <button
          type="button"
          onClick={() => onNavigate('/')}
          className="text-[14px] font-semibold tracking-tight text-[#17191d] hover:opacity-80"
        >
          Grootiyana
        </button>

        <button
          type="button"
          onClick={() => onNavigate('/')}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#e8e8ea] bg-white px-2.5 py-1 text-[11px] font-medium text-[#626773] transition-colors hover:text-[#17191d]"
        >
          <LogOut className="h-3 w-3" />
          Sign out
        </button>
      </header>

      <LowStockBanner
        message={lowStockAlert}
        onDismiss={() => setLowStockAlert(null)}
        onNavigateStock={() => onNavigate('/stock')}
      />

      {/* Sidebar + Full-Screen Main Workspace */}
      <div className="flex flex-1 overflow-hidden">
        <aside className="hidden w-[200px] shrink-0 flex-col justify-between border-r border-[#e8e8ea] bg-[#f3f3f1]/70 p-3 md:flex">
          <div className="space-y-5">
            <div>
              <p className="px-2 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#626773]">
                Operations
              </p>
              <nav className="space-y-0.5 text-[12px]">
                {OPERATIONS_NAV.map((item) => {
                  const Icon = item.icon;
                  const active = isActive(item.path);
                  return (
                    <button
                      key={item.path}
                      type="button"
                      onClick={() => onNavigate(item.path)}
                      className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left transition-colors ${
                        active
                          ? 'bg-[#eeedf1] font-semibold text-[#17191d]'
                          : 'text-[#626773] hover:bg-[#eeedf1]/60 hover:text-[#17191d]'
                      }`}
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon
                          className={`h-4 w-4 ${active ? 'text-[#465439]' : 'text-[#626773]'}`}
                        />
                        <span>{item.label}</span>
                      </span>
                      {item.path === '/decisions' && openDecisions > 0 && (
                        <span className="rounded bg-[#f3e9d8] px-1.5 py-0.5 text-[10px] font-semibold text-[#826338]">
                          {openDecisions}
                        </span>
                      )}
                    </button>
                  );
                })}
              </nav>
            </div>

            <div>
              <p className="px-2 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#626773]">
                System
              </p>
              <nav className="space-y-0.5 text-[12px]">
                {SYSTEM_NAV.map((item) => {
                  const Icon = item.icon;
                  const active = isActive(item.path);
                  return (
                    <button
                      key={item.path}
                      type="button"
                      onClick={() => onNavigate(item.path)}
                      className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors ${
                        active
                          ? 'bg-[#eeedf1] font-semibold text-[#17191d]'
                          : 'text-[#626773] hover:bg-[#eeedf1]/60 hover:text-[#17191d]'
                      }`}
                    >
                      <Icon
                        className={`h-4 w-4 ${active ? 'text-[#465439]' : 'text-[#626773]'}`}
                      />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </nav>
            </div>
          </div>

          <div className="rounded-xl border border-[#e8e8ea] bg-white/70 p-2.5 text-[11px] text-[#626773]">
            <p className="font-semibold text-[#17191d]">WhatsApp Bridge</p>
            <p className="mt-0.5 text-[10px]">Baileys ready</p>
          </div>
        </aside>

        <main className="flex-1 overflow-y-auto bg-white">
          {/* Mobile compact nav */}
          <div className="flex gap-1.5 overflow-x-auto border-b border-[#e8e8ea] bg-[#f3f3f1]/60 px-3 py-2 md:hidden">
            {[...OPERATIONS_NAV, ...SYSTEM_NAV].map((item) => (
              <button
                key={item.path}
                type="button"
                onClick={() => onNavigate(item.path)}
                className={`shrink-0 rounded-md px-2.5 py-1 text-xs font-medium ${
                  isActive(item.path)
                    ? 'bg-[#eeedf1] text-[#17191d]'
                    : 'text-[#626773]'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
          {children}
        </main>
      </div>
    </div>
  );
}
