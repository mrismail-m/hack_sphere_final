import { useCallback, useEffect, useState } from 'react';
import { Download, Search } from 'lucide-react';
import { formatPaisa, ownerApi, type StockItem } from '@/lib/api';
import { type SseEvent } from '@/lib/sse';

interface StockProps {
  lastEvent: SseEvent | null;
}

export function Stock({ lastEvent }: StockProps) {
  const [items, setItems] = useState<StockItem[]>([]);
  const [query, setQuery] = useState('');
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await ownerApi.getStock();
      setItems(res.items || []);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load stock');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (lastEvent && ['stock_changed', 'low_stock', 'data_imported', 'demo_reset'].includes(lastEvent.type)) {
      void load();
    }
  }, [lastEvent, load]);

  const filtered = items.filter(
    (item) =>
      item.name.toLowerCase().includes(query.toLowerCase()) ||
      item.sku.toLowerCase().includes(query.toLowerCase()),
  );

  return (
    <div className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e8e8ea] pb-4">
        <div>
          <h1 className="text-base font-semibold text-[#17191d]">Inventory Stock</h1>
          <p className="text-xs text-[#626773]">Live stock levels, thresholds, and catalog exports.</p>
        </div>

        <div className="flex items-center gap-2">
          <a
            href="/api/outputs/exports/stock.csv"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#e8e8ea] bg-white px-3 py-1.5 text-xs font-medium text-[#17191d] hover:bg-[#f3f3f1]"
          >
            <Download className="h-3.5 w-3.5" />
            Export Stock
          </a>
        </div>
      </div>

      <div className="mt-4 flex items-center gap-2 rounded-lg border border-[#e8e8ea] bg-white px-3 py-2">
        <Search className="h-3.5 w-3.5 text-[#626773]" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search SKU or product name..."
          className="w-full text-xs outline-none"
        />
      </div>

      {error && <p className="mt-3 text-xs text-rose-600">{error}</p>}

      <div className="mt-4 overflow-hidden rounded-xl border border-[#e8e8ea] bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#e8e8ea] bg-[#f3f3f1]/70 text-[11px] font-semibold text-[#626773]">
            <tr>
              <th className="px-4 py-2.5">SKU</th>
              <th className="px-4 py-2.5">Product</th>
              <th className="px-4 py-2.5 text-right">Stock Qty</th>
              <th className="px-4 py-2.5 text-right">Price</th>
              <th className="px-4 py-2.5 text-right">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#e8e8ea]">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-[#626773]">
                  No stock items available.
                </td>
              </tr>
            ) : (
              filtered.map((item) => {
                const badgeClass =
                  item.status === 'OUT'
                    ? 'bg-rose-100 text-rose-800'
                    : item.status === 'LOW'
                      ? 'bg-[#f3e9d8] text-[#826338]'
                      : 'bg-[#dbeee1] text-[#192e21]';
                return (
                  <tr key={item.sku} className="hover:bg-[#f3f3f1]/40">
                    <td className="px-4 py-2.5 font-mono text-[11px] text-[#626773]">{item.sku}</td>
                    <td className="px-4 py-2.5 font-medium text-[#17191d]">{item.name}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums">
                      {item.available_display ||
                        `${item.stock_qty ?? item.available_base ?? 0} ${item.sale_unit || item.unit || ''}`}
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-[#626773]">
                      {item.price_paisa !== undefined ? formatPaisa(item.price_paisa) : '-'}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <span className={`rounded px-2 py-0.5 text-[10px] font-semibold ${badgeClass}`}>
                        {item.status}
                      </span>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
