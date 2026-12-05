import { formatPaisa } from '@/lib/api';

export interface DiffLine {
  name: string;
  qty_display?: string;
  old_qty_display?: string;
  qty_before?: string;
  new_qty_display?: string;
  line_total?: number;
  old_total?: number;
  line_total_before?: number;
  new_total?: number;
  kind?: 'changed' | 'added' | 'removed' | 'unchanged';
}

interface DiffTableProps {
  changed?: DiffLine[];
  added?: DiffLine[];
  removed?: DiffLine[];
  unchanged?: DiffLine[];
  totalBefore?: number;
  totalAfter?: number;
}

export function DiffTable({
  changed = [],
  added = [],
  removed = [],
  unchanged = [],
  totalBefore,
  totalAfter,
}: DiffTableProps) {
  const rows: DiffLine[] = [
    ...changed.map((r) => ({ ...r, kind: 'changed' as const })),
    ...added.map((r) => ({ ...r, kind: 'added' as const })),
    ...removed.map((r) => ({ ...r, kind: 'removed' as const })),
    ...unchanged.map((r) => ({ ...r, kind: 'unchanged' as const })),
  ];

  if (!rows.length) {
    return (
      <p className="rounded-xl border border-[#e8e8ea] bg-[#f3f3f1]/50 p-4 text-xs text-[#626773]">
        No version diff recorded for this order.
      </p>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-[#e8e8ea] bg-white">
      <table className="w-full text-left text-xs">
        <thead className="border-b border-[#e8e8ea] bg-[#f3f3f1]/70 text-[11px] font-semibold text-[#626773]">
          <tr>
            <th className="px-3.5 py-2.5">Change</th>
            <th className="px-3.5 py-2.5">Item</th>
            <th className="px-3.5 py-2.5">Quantity</th>
            <th className="px-3.5 py-2.5 text-right">Line Total</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#e8e8ea]">
          {rows.map((row, idx) => {
            const isRemoved = row.kind === 'removed';
            const isAdded = row.kind === 'added';
            const isChanged = row.kind === 'changed';
            const oldQuantity = row.qty_before ?? row.old_qty_display;
            const newQuantity = row.qty_display ?? row.new_qty_display;
            const oldTotal = row.line_total_before ?? row.old_total;
            const newTotal = row.line_total ?? row.new_total;
            return (
              <tr
                key={`${row.name}-${idx}`}
                className={
                  isRemoved
                    ? 'bg-rose-50/50 text-rose-800'
                    : isAdded
                      ? 'bg-emerald-50/50 text-emerald-900'
                      : isChanged
                        ? 'bg-amber-50/40 text-[#17191d]'
                        : 'text-[#626773]'
                }
              >
                <td className="px-3.5 py-2 font-medium capitalize">{row.kind}</td>
                <td className={`px-3.5 py-2 font-medium ${isRemoved ? 'line-through' : ''}`}>
                  {row.name}
                </td>
                <td className="px-3.5 py-2 tabular-nums">
                  {isChanged && oldQuantity && newQuantity
                    ? `${oldQuantity} → ${newQuantity}`
                    : newQuantity || oldQuantity || '-'}
                </td>
                <td className="px-3.5 py-2 text-right tabular-nums">
                  {isChanged && oldTotal !== undefined && newTotal !== undefined
                    ? `${formatPaisa(oldTotal)} → ${formatPaisa(newTotal)}`
                    : newTotal !== undefined ? formatPaisa(newTotal) : '-'}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {totalBefore !== undefined && totalAfter !== undefined && (
        <div className="flex items-center justify-between border-t border-[#e8e8ea] bg-[#f3f3f1]/60 px-3.5 py-2 text-xs font-semibold text-[#17191d]">
          <span>Total Delta</span>
          <span className="tabular-nums">
            {formatPaisa(totalBefore)} -&gt; {formatPaisa(totalAfter)} (
            {totalAfter - totalBefore >= 0 ? '+' : ''}
            {formatPaisa(totalAfter - totalBefore)})
          </span>
        </div>
      )}
    </div>
  );
}
