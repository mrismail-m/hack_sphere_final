import { useEffect, useState } from 'react';
import { ArrowLeft, Download } from 'lucide-react';
import { formatPaisa, ownerApi } from '@/lib/api';
import { type DiffLine, DiffTable } from '@/components/DiffTable';
import { type AppRoute } from '@/components/AppShell';

interface OrderDetailProps {
  orderId: string;
  onNavigate: (path: AppRoute) => void;
}

export function OrderDetail({ orderId, onNavigate }: OrderDetailProps) {
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    ownerApi
      .getOrderDetail(orderId)
      .then((res) => {
        setDetail(res);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load order'));
  }, [orderId]);

  const versions = (detail?.versions as Array<Record<string, unknown>>) || [];
  const lines = (detail?.lines as Array<Record<string, unknown>>) || [];
  const messages = (detail?.messages as Array<Record<string, unknown>>) || [];
  const stockMoves = (detail?.stock_moves as Array<Record<string, unknown>>) || [];
  const ledger = (detail?.ledger as Array<Record<string, unknown>>) || [];
  const diff = (detail?.diff as Record<string, unknown>) || {};

  return (
    <div className="space-y-5 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e8e8ea] pb-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => onNavigate('/board')}
            className="inline-flex items-center gap-1 rounded-lg border border-[#e8e8ea] bg-white px-2.5 py-1.5 text-xs font-medium text-[#626773] hover:text-[#17191d]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Board
          </button>
          <div>
            <h1 className="font-mono text-base font-semibold text-[#17191d]">Order {orderId}</h1>
            <p className="text-xs text-[#626773]">
              Versions, v1-&gt;v2 diff, invoices, stock moves, and ledger entries.
            </p>
          </div>
        </div>

        <div className="flex gap-2">
          <a
            href={`/api/outputs/invoices/${encodeURIComponent(orderId)}?lang=en`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#e8e8ea] bg-white px-3 py-1.5 text-xs font-medium text-[#17191d] hover:bg-[#f3f3f1]"
          >
            <Download className="h-3.5 w-3.5" />
            EN PDF
          </a>
          <a
            href={`/api/outputs/invoices/${encodeURIComponent(orderId)}?lang=ur`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#e8e8ea] bg-white px-3 py-1.5 text-xs font-medium text-[#17191d] hover:bg-[#f3f3f1]"
          >
            <Download className="h-3.5 w-3.5" />
            UR PDF
          </a>
        </div>
      </div>

      {error && <p className="text-xs text-rose-600">{error}</p>}

      <section className="space-y-2">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-[#626773]">
          Version Diff
        </h2>
        <DiffTable
          changed={(diff.changed as DiffLine[]) || []}
          added={(diff.added as DiffLine[]) || []}
          removed={(diff.removed as DiffLine[]) || []}
          unchanged={(diff.unchanged as DiffLine[]) || []}
          totalBefore={diff.total_before as number | undefined}
          totalAfter={diff.total_after as number | undefined}
        />
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="rounded-xl border border-[#e8e8ea] bg-white p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#626773]">
            Current Lines ({lines.length})
          </h2>
          <div className="mt-3 space-y-2 text-xs">
            {lines.length === 0 ? (
              <p className="text-[#626773]">No line items recorded.</p>
            ) : (
              lines.map((line, i) => (
                <div key={i} className="flex justify-between border-b border-[#e8e8ea]/60 pb-1.5">
                  <span className="font-medium text-[#17191d]">
                    {String(line.name || line.sku || 'Item')} ({String(line.qty_display || line.qty || '')})
                  </span>
                  <span className="tabular-nums text-[#626773]">
                    {formatPaisa(line.line_total_paisa as number | undefined)}
                  </span>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="rounded-xl border border-[#e8e8ea] bg-white p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#626773]">
            Versions ({versions.length}) · Stock Moves ({stockMoves.length}) · Ledger ({ledger.length})
          </h2>
          <div className="mt-3 space-y-2 text-xs text-[#626773]">
            {versions.length === 0 ? (
              <p>No version snapshots yet.</p>
            ) : (
              versions.map((v, i) => (
                <div key={i} className="flex justify-between border-b border-[#e8e8ea]/60 pb-1.5">
                  <span className="font-medium text-[#17191d]">v{String(v.version || i + 1)}</span>
                  <span className="tabular-nums">{formatPaisa(v.total_paisa as number | undefined)}</span>
                </div>
              ))
            )}
          </div>
        </section>
      </div>

      <section className="rounded-xl border border-[#e8e8ea] bg-white p-4">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-[#626773]">
          Chat Log ({messages.length})
        </h2>
        <div className="mt-3 space-y-2 text-xs">
          {messages.length === 0 ? (
            <p className="text-[#626773]">No messages linked to this order.</p>
          ) : (
            messages.map((m, i) => (
              <div key={i} className="rounded-lg bg-[#f3f3f1]/70 px-3 py-2">
                <span className="font-semibold text-[#17191d]">
                  {String(m.direction || 'msg')}:{' '}
                </span>
                <span className="text-[#626773]">{String(m.text || m.text_redacted || '')}</span>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
