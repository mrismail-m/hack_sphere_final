import { useCallback, useEffect, useState } from 'react';
import { ArrowRight, RefreshCw } from 'lucide-react';
import { type BoardColumns, type FulfillmentStatus, formatPaisa, ownerApi } from '@/lib/api';
import { type SseEvent } from '@/lib/sse';
import { type AppRoute } from '@/components/AppShell';

type ColKey = keyof BoardColumns;

const COLUMNS: Array<{ key: ColKey; label: string; dot: string }> = [
  { key: 'needs_clarification', label: 'Clarify', dot: 'bg-amber-400' },
  { key: 'new', label: 'New', dot: 'bg-[#82a798]' },
  { key: 'packed', label: 'Packed', dot: 'bg-sky-400' },
  { key: 'delivered', label: 'Delivered', dot: 'bg-emerald-400' },
];

const ACTIONS: Partial<Record<string, FulfillmentStatus[]>> = {
  confirmed: ['packed'],
  packed: ['out_for_delivery', 'delivered'],
  out_for_delivery: ['delivered'],
};

const ACTION_LABELS: Record<FulfillmentStatus, string> = {
  packed: 'Mark packed',
  out_for_delivery: 'Out for delivery',
  delivered: 'Mark delivered',
};

interface BoardProps {
  onNavigate: (path: AppRoute) => void;
  lastEvent: SseEvent | null;
}

export function Board({ onNavigate, lastEvent }: BoardProps) {
  const [columns, setColumns] = useState<BoardColumns>({
    new: [],
    needs_clarification: [],
    packed: [],
    delivered: [],
  });
  const [salesPaisa, setSalesPaisa] = useState<number>(0);
  const [outOfStockLabel, setOutOfStockLabel] = useState<string>('None');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [updatingStatus, setUpdatingStatus] = useState(false);

  const loadBoard = useCallback(async () => {
    try {
      const [boardRes, summaryRes, stockRes] = await Promise.all([
        ownerApi.getBoard(),
        ownerApi.getSummary().catch(() => null),
        ownerApi.getStock().catch(() => null),
      ]);
      setColumns(boardRes.columns);
      if (summaryRes) {
        setSalesPaisa(summaryRes.sales_paisa || 0);
      }
      if (stockRes?.items?.length) {
        const out = stockRes.items.filter(
          (i) => i.status === 'OUT' || (i.available_base ?? i.stock_qty ?? 1) <= 0,
        );
        setOutOfStockLabel(out.length ? out[0].name : 'All stocked');
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load board');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBoard();
    const timer = window.setInterval(loadBoard, 5000);
    return () => window.clearInterval(timer);
  }, [loadBoard]);

  useEffect(() => {
    if (!lastEvent) return;
    if (
      ['order_updated', 'decision_created', 'decision_resolved', 'stock_changed', 'demo_reset'].includes(
        lastEvent.type,
      )
    ) {
      loadBoard();
    }
  }, [lastEvent, loadBoard]);

  const updateStatus = async (orderId: string, status: FulfillmentStatus) => {
    setUpdatingStatus(true);
    setStatusError(null);
    try {
      await ownerApi.setOrderStatus(orderId, status);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to update status';
      setStatusError(`${orderId} · ${message}`);
    } finally {
      await loadBoard();
      setUpdatingStatus(false);
    }
  };

  const totalActive =
    columns.new.length +
    columns.needs_clarification.length +
    columns.packed.length +
    columns.delivered.length;

  return (
    <div className="flex h-full flex-col">
      {/* Top 3 Gradient Metric Cards (matching HeroSection OwnerMacWindow) */}
      <div className="grid grid-cols-1 gap-3 border-b border-[#e8e8ea] p-4 sm:grid-cols-3">
        <div
          className="rounded-xl border border-white/60 px-4 py-3 shadow-xs"
          style={{
            background:
              'radial-gradient(ellipse at 12% 0%, #e5f5a6, transparent 70%), linear-gradient(135deg, #9bdb70, #4bb875)',
            color: '#192e21',
          }}
        >
          <p className="text-[11px] font-medium opacity-85">Sales Today</p>
          <p className="mt-0.5 text-xl font-semibold tabular-nums">{formatPaisa(salesPaisa)}</p>
        </div>

        <div
          className="rounded-xl border border-white/60 px-4 py-3 shadow-xs"
          style={{
            background:
              'radial-gradient(ellipse at 10% 0%, #f9dbd3, transparent 68%), linear-gradient(135deg, #ffaa6b, #ef8d42)',
            color: '#402710',
          }}
        >
          <p className="text-[11px] font-medium opacity-85">Active Orders</p>
          <p className="mt-0.5 text-xl font-semibold tabular-nums">{totalActive}</p>
        </div>

        <div
          className="rounded-xl border border-white/60 px-4 py-3 shadow-xs"
          style={{
            background: 'linear-gradient(145deg, #f4ecff, #b8a5f4)',
            color: '#33294b',
          }}
        >
          <p className="text-[11px] font-medium opacity-85">Out of Stock</p>
          <p className="mt-0.5 truncate text-xl font-semibold">{outOfStockLabel}</p>
        </div>
      </div>

      {/* Toolbar */}
      <div className="flex items-center justify-between px-4 pt-3">
        <div className="flex items-center gap-2">
          <h1 className="text-sm font-semibold text-[#17191d]">Order Board</h1>
          {(statusError || error) && (
            <span role="alert" className="text-xs text-rose-600">{statusError || error}</span>
          )}
        </div>
        <button
          type="button"
          onClick={() => void loadBoard()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#e8e8ea] bg-white px-2.5 py-1 text-xs font-medium text-[#626773] hover:text-[#17191d]"
        >
          <RefreshCw className={`h-3 w-3 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      <div className="grid flex-1 grid-cols-1 gap-3 p-4 md:grid-cols-2 xl:grid-cols-4">
        {COLUMNS.map((col) => {
          const colCards = columns[col.key] || [];
          return (
            <div
              key={col.key}
              className="flex min-h-[320px] flex-col rounded-xl border border-[#e8e8ea] bg-[#f3f3f1]/75 p-2.5"
            >
              <div className="mb-2.5 flex items-center justify-between px-1">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#17191d]">
                  <span className={`h-2 w-2 rounded-full ${col.dot}`} />
                  {col.label}
                </span>
                <span className="rounded bg-[#eeedf1] px-1.5 py-0.5 text-[10px] font-semibold text-[#626773]">
                  {colCards.length}
                </span>
              </div>

              <div className="flex-1 space-y-2.5 overflow-y-auto">
                {colCards.length === 0 ? (
                  <div className="rounded-lg border border-dashed border-[#e8e8ea] p-4 text-center text-[11px] text-[#626773]">
                    No orders
                  </div>
                ) : (
                  colCards.map((card) => (
                    <div
                      key={card.order_id}
                      onClick={() => onNavigate(`/orders/${card.order_id}`)}
                      className="cursor-pointer rounded-xl border border-[#e8e8ea] bg-white p-3 shadow-2xs transition-all hover:border-[#465439]/40 hover:shadow-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-semibold text-[#17191d]">
                          {card.order_id}
                        </span>
                        <span className="text-[11px] text-[#626773]">{card.badge}</span>
                      </div>

                      <p className="mt-1.5 truncate text-xs font-semibold text-[#17191d]">
                        {card.customer_name || card.phone_masked || card.customer_id}
                      </p>

                      {card.items_summary && (
                        <p className="mt-1 line-clamp-2 text-[11px] leading-snug text-[#626773]">
                          {card.items_summary}
                        </p>
                      )}

                      <div className="mt-1.5 flex items-center justify-end text-[11px] text-[#626773]">
                        <span className="font-semibold tabular-nums text-[#17191d]">
                          {formatPaisa(card.total_paisa)}
                        </span>
                      </div>

                      {card.flags && card.flags.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1">
                          {card.flags.slice(0, 3).map((flag) => (
                            <span
                              key={flag}
                              className="rounded bg-[#f3e9d8] px-1.5 py-0.5 text-[9px] font-semibold text-[#826338]"
                            >
                              {flag}
                            </span>
                          ))}
                        </div>
                      )}

                      {ACTIONS[card.status] && (
                        <div className="mt-2.5 flex flex-wrap justify-end gap-1 border-t border-[#e8e8ea]/70 pt-2">
                          {ACTIONS[card.status]?.map((status) => (
                            <button
                              key={status}
                              type="button"
                              disabled={updatingStatus}
                              onClick={(e) => {
                                e.stopPropagation();
                                void updateStatus(card.order_id, status);
                              }}
                              className="inline-flex items-center gap-1 rounded-md bg-[#eeedf1] px-2 py-1 text-[10px] font-medium text-[#17191d] hover:bg-[#dbeee1] disabled:opacity-60"
                            >
                              {ACTION_LABELS[status]}
                              <ArrowRight className="h-2.5 w-2.5" />
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
