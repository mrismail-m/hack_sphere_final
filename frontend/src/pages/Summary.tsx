import { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { type DailySummary, formatPaisa, ownerApi } from '@/lib/api';

export function Summary() {
  const [summary, setSummary] = useState<DailySummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    ownerApi
      .getSummary()
      .then((res) => {
        setSummary(res);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load summary'));
  }, []);

  const statusEntries = Object.entries(summary?.by_status || {});
  const maxStatusCount = Math.max(1, ...statusEntries.map(([, v]) => v));
  const tokenEntries = Object.entries(summary?.tokens_by_provider || {});

  return (
    <div className="space-y-5 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e8e8ea] pb-4">
        <div>
          <h1 className="text-base font-semibold text-[#17191d]">Daily Summary</h1>
          <p className="text-xs text-[#626773]">
            {summary?.day || 'Today'} · Sales, credit/cash split, top items, and LLM token usage.
          </p>
        </div>

        <a
          href="/api/outputs/exports/ledger.csv"
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#e8e8ea] bg-white px-3 py-1.5 text-xs font-medium text-[#17191d] hover:bg-[#f3f3f1]"
        >
          <Download className="h-3.5 w-3.5" />
          Export Ledger
        </a>
      </div>

      {error && <p className="text-xs text-rose-600">{error}</p>}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div
          className="rounded-xl border border-white/60 px-4 py-3 shadow-xs"
          style={{
            background:
              'radial-gradient(ellipse at 12% 0%, #e5f5a6, transparent 70%), linear-gradient(135deg, #9bdb70, #4bb875)',
            color: '#192e21',
          }}
        >
          <p className="text-[11px] font-medium opacity-85">Total Sales</p>
          <p className="mt-0.5 text-xl font-semibold tabular-nums">
            {formatPaisa(summary?.sales_paisa)}
          </p>
        </div>
        <div
          className="rounded-xl border border-white/60 px-4 py-3 shadow-xs"
          style={{
            background:
              'radial-gradient(ellipse at 10% 0%, #f9dbd3, transparent 68%), linear-gradient(135deg, #ffaa6b, #ef8d42)',
            color: '#402710',
          }}
        >
          <p className="text-[11px] font-medium opacity-85">Credit</p>
          <p className="mt-0.5 text-xl font-semibold tabular-nums">
            {formatPaisa(summary?.credit_paisa)}
          </p>
        </div>
        <div
          className="rounded-xl border border-white/60 px-4 py-3 shadow-xs"
          style={{
            background: 'linear-gradient(145deg, #f4ecff, #b8a5f4)',
            color: '#33294b',
          }}
        >
          <p className="text-[11px] font-medium opacity-85">Cash</p>
          <p className="mt-0.5 text-xl font-semibold tabular-nums">
            {formatPaisa(summary?.cash_paisa)}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="rounded-xl border border-[#e8e8ea] bg-white p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#626773]">
            Orders by Status
          </h2>
          <div className="mt-3 space-y-2.5">
            {statusEntries.length === 0 ? (
              <p className="text-xs text-[#626773]">No status data yet.</p>
            ) : (
              statusEntries.map(([status, count]) => (
                <div key={status} className="space-y-1 text-xs">
                  <div className="flex justify-between">
                    <span className="font-medium capitalize text-[#17191d]">{status}</span>
                    <span className="tabular-nums text-[#626773]">{count}</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-[#eeedf1]">
                    <div
                      className="h-full rounded-full bg-[#465439]"
                      style={{ width: `${(count / maxStatusCount) * 100}%` }}
                    />
                  </div>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="rounded-xl border border-[#e8e8ea] bg-white p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#626773]">
            Tokens by Provider
          </h2>
          <div className="mt-3 space-y-2 text-xs">
            {tokenEntries.length === 0 ? (
              <p className="text-[#626773]">No LLM spans recorded today.</p>
            ) : (
              tokenEntries.map(([provider, tokens]) => (
                <div key={provider} className="flex justify-between border-b border-[#e8e8ea]/60 pb-1.5">
                  <span className="font-medium capitalize text-[#17191d]">{provider}</span>
                  <span className="font-mono tabular-nums text-[#626773]">
                    {tokens.toLocaleString()} tokens
                  </span>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
