import { useCallback, useEffect, useState } from 'react';
import { Check, MessageSquare, Pencil, XCircle } from 'lucide-react';
import { type DecisionItem, ownerApi } from '@/lib/api';
import { type SseEvent } from '@/lib/sse';
import { type AppRoute } from '@/components/AppShell';

interface DecisionsProps {
  onNavigate: (path: AppRoute) => void;
  lastEvent: SseEvent | null;
}

export function Decisions({ onNavigate, lastEvent }: DecisionsProps) {
  const [statusFilter, setStatusFilter] = useState<'open' | 'resolved'>('open');
  const [decisions, setDecisions] = useState<DecisionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Correct modal state
  const [correctTarget, setCorrectTarget] = useState<DecisionItem | null>(null);
  const [correctSku, setCorrectSku] = useState('');
  const [correctQty, setCorrectQty] = useState('');
  const [correctUnit, setCorrectUnit] = useState('');
  const [correctCredit, setCorrectCredit] = useState(false);

  // Reply inline state
  const [replyTargetId, setReplyTargetId] = useState<number | null>(null);
  const [replyText, setReplyText] = useState('');

  const load = useCallback(async () => {
    try {
      const res = await ownerApi.listDecisions(statusFilter);
      setDecisions(res.decisions || []);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load decisions');
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!lastEvent) return;
    if (['decision_created', 'decision_resolved', 'demo_reset'].includes(lastEvent.type)) {
      void load();
    }
  }, [lastEvent, load]);

  const handleApprove = async (id: number) => {
    await ownerApi.approveDecision(id);
    await load();
  };

  const handleReject = async (id: number) => {
    await ownerApi.rejectDecision(id, 'Rejected by owner');
    await load();
  };

  const handleCorrectSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!correctTarget) return;
    const targetId = correctTarget.decision_id ?? correctTarget.id ?? 0;
    await ownerApi.correctDecision(targetId, {
      sku: correctSku || undefined,
      qty: correctQty ? Number(correctQty) : undefined,
      unit: correctUnit || undefined,
      approve_credit: correctCredit,
    });
    setCorrectTarget(null);
    setCorrectSku('');
    setCorrectQty('');
    setCorrectUnit('');
    setCorrectCredit(false);
    await load();
  };

  const handleReplySubmit = async (id: number) => {
    if (!replyText.trim()) return;
    await ownerApi.replyDecision(id, replyText.trim());
    setReplyTargetId(null);
    setReplyText('');
    await load();
  };

  return (
    <div className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e8e8ea] pb-4">
        <div>
          <h1 className="text-base font-semibold text-[#17191d]">Decisions Queue</h1>
          <p className="text-xs text-[#626773]">
            Flagged orders, credit limits, and customer escalations requiring review.
          </p>
        </div>

        <div className="flex rounded-lg border border-[#e8e8ea] bg-[#f3f3f1] p-0.5 text-xs">
          {(['open', 'resolved'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setStatusFilter(tab)}
              className={`rounded-md px-3 py-1 font-medium capitalize ${
                statusFilter === tab ? 'bg-white text-[#17191d] shadow-2xs' : 'text-[#626773]'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {error && <p className="mt-3 text-xs text-rose-600">{error}</p>}

      <div className="mt-4 space-y-3">
        {loading ? (
          <p className="text-xs text-[#626773]">Loading decisions...</p>
        ) : decisions.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#e8e8ea] bg-[#f3f3f1]/40 p-8 text-center text-xs text-[#626773]">
            No {statusFilter} decisions.
          </div>
        ) : (
          decisions.map((d) => {
            const decId = d.decision_id ?? d.id ?? 0;
            const kindLabel = d.kind || d.reason || 'REVIEW';
            const orderId = d.order?.order_id || d.order_id;
            const summaryText = d.summary || d.text_redacted;
            return (
              <div
                key={decId}
                className="rounded-xl border border-[#e8e8ea] bg-white p-4 shadow-2xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-[#17191d]">
                        #{decId}
                      </span>
                      <span className="rounded bg-[#f3e9d8] px-2 py-0.5 text-[11px] font-semibold text-[#826338]">
                        {kindLabel}
                      </span>
                      {orderId && (
                        <button
                          type="button"
                          onClick={() => onNavigate(`/orders/${orderId}`)}
                          className="font-mono text-xs font-medium text-[#465439] underline underline-offset-2"
                        >
                          Order {orderId}
                        </button>
                      )}
                      {d.customer?.phone_masked && (
                        <span className="text-[11px] text-[#626773]">
                          {d.customer.name || d.customer.phone_masked}
                        </span>
                      )}
                    </div>
                    {summaryText && (
                      <p className="mt-2 rounded-lg bg-[#f3f3f1]/70 px-3 py-2 text-xs text-[#17191d]">
                        {summaryText}
                      </p>
                    )}
                    {d.flags && d.flags.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {d.flags.map((f) => (
                          <span
                            key={f}
                            className="rounded bg-[#eeedf1] px-2 py-0.5 text-[10px] font-medium text-[#626773]"
                          >
                            {f}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  {statusFilter === 'open' && (
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => void handleApprove(decId)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#465439] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#38442e]"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => setCorrectTarget(d)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#e8e8ea] bg-white px-3 py-1.5 text-xs font-medium text-[#17191d] hover:bg-[#f3f3f1]"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                        Correct
                      </button>
                      <button
                        type="button"
                        onClick={() => setReplyTargetId(replyTargetId === decId ? null : decId)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#e8e8ea] bg-white px-3 py-1.5 text-xs font-medium text-[#17191d] hover:bg-[#f3f3f1]"
                      >
                        <MessageSquare className="h-3.5 w-3.5" />
                        Reply
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleReject(decId)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Reject
                      </button>
                    </div>
                  )}
                </div>

                {replyTargetId === decId && (
                  <div className="mt-3 flex gap-2 border-t border-[#e8e8ea] pt-3">
                    <input
                      type="text"
                      value={replyText}
                      onChange={(e) => setReplyText(e.target.value)}
                      placeholder="Type reply to customer (sent as owner)..."
                      className="flex-1 rounded-lg border border-[#e8e8ea] px-3 py-1.5 text-xs outline-none focus:border-[#465439]"
                    />
                    <button
                      type="button"
                      onClick={() => void handleReplySubmit(decId)}
                      className="rounded-lg bg-[#17191d] px-3 py-1.5 text-xs font-medium text-white"
                    >
                      Send
                    </button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>

      {/* Correct Dialog */}
      {correctTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4 backdrop-blur-xs">
          <form
            onSubmit={handleCorrectSubmit}
            className="w-full max-w-md rounded-2xl border border-[#e8e8ea] bg-white p-5 shadow-xl"
          >
            <h2 className="text-sm font-semibold text-[#17191d]">
              Correct Decision #{correctTarget.decision_id ?? correctTarget.id}
            </h2>
            <div className="mt-4 space-y-3 text-xs">
              <label className="block">
                <span className="font-medium text-[#626773]">SKU</span>
                <input
                  type="text"
                  value={correctSku}
                  onChange={(e) => setCorrectSku(e.target.value)}
                  placeholder="e.g. BASMATI-1KG"
                  className="mt-1 w-full rounded-lg border border-[#e8e8ea] px-3 py-2 outline-none focus:border-[#465439]"
                />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <span className="font-medium text-[#626773]">Quantity</span>
                  <input
                    type="number"
                    step="any"
                    value={correctQty}
                    onChange={(e) => setCorrectQty(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-[#e8e8ea] px-3 py-2 outline-none focus:border-[#465439]"
                  />
                </label>
                <label className="block">
                  <span className="font-medium text-[#626773]">Unit</span>
                  <input
                    type="text"
                    value={correctUnit}
                    onChange={(e) => setCorrectUnit(e.target.value)}
                    placeholder="kg / pack / dz"
                    className="mt-1 w-full rounded-lg border border-[#e8e8ea] px-3 py-2 outline-none focus:border-[#465439]"
                  />
                </label>
              </div>
              <label className="flex items-center gap-2 pt-1">
                <input
                  type="checkbox"
                  checked={correctCredit}
                  onChange={(e) => setCorrectCredit(e.target.checked)}
                />
                <span className="font-medium text-[#17191d]">Approve credit override</span>
              </label>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setCorrectTarget(null)}
                className="rounded-lg border border-[#e8e8ea] px-3 py-1.5 text-xs font-medium text-[#626773]"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-lg bg-[#465439] px-3 py-1.5 text-xs font-medium text-white"
              >
                Save Correction
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
