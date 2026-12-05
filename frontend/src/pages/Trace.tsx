import { useEffect, useState } from 'react';
import { DownloadLink } from '@/components/DownloadLink';
import { ownerApi, type SpanRow, type TraceRow } from '@/lib/api';

export function Trace() {
  const [traces, setTraces] = useState<TraceRow[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [spans, setSpans] = useState<SpanRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    ownerApi
      .listTraces()
      .then((res) => {
        setTraces(res.traces || []);
        if (res.traces?.length) {
          setSelectedId(res.traces[0].trace_id);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load traces'));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    ownerApi
      .getTrace(selectedId)
      .then((res) => setSpans(res.spans || []))
      .catch(() => setSpans([]));
  }, [selectedId]);

  return (
    <div className="grid h-full grid-cols-1 lg:grid-cols-12">
      {/* Trace list */}
      <div className="border-b border-[#e8e8ea] p-4 lg:col-span-5 lg:border-r lg:border-b-0">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-base font-semibold text-[#17191d]">Execution Traces</h1>
          <DownloadLink href="/api/traces/export.jsonl" label="Trace JSONL" />
        </div>
        <p className="text-xs text-[#626773]">Click a trace to inspect its span waterfall.</p>
        {error && <p className="mt-2 text-xs text-rose-600">{error}</p>}

        <div className="mt-3 space-y-2">
          {traces.length === 0 ? (
            <p className="text-xs text-[#626773]">No traces recorded yet.</p>
          ) : (
            traces.map((t) => (
              <button
                key={t.trace_id}
                type="button"
                onClick={() => setSelectedId(t.trace_id)}
                className={`w-full rounded-xl border p-3 text-left transition-colors ${
                  selectedId === t.trace_id
                    ? 'border-[#465439] bg-[#dbeee1]/40'
                    : 'border-[#e8e8ea] bg-white hover:bg-[#f3f3f1]/60'
                }`}
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-mono font-semibold text-[#17191d]">
                    {t.trace_id.slice(0, 12)}
                  </span>
                  <span className="rounded bg-[#eeedf1] px-1.5 py-0.5 text-[10px] text-[#626773]">
                    {t.channel || 'unknown'}
                  </span>
                </div>
                <div className="mt-1 flex justify-between text-[11px] text-[#626773]">
                  <span>{t.latency_ms !== null ? `${t.latency_ms} ms` : '-'}</span>
                  <span>{t.total_tokens !== null ? `${t.total_tokens} tok` : 'Usage not reported'}</span>
                </div>
              </button>
            ))
          )}
        </div>
      </div>

      {/* Span waterfall */}
      <div className="p-4 lg:col-span-7">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-[#626773]">
          Span Waterfall {selectedId ? `· ${selectedId}` : ''}
        </h2>
        <div className="mt-3 space-y-2.5">
          {spans.length === 0 ? (
            <p className="text-xs text-[#626773]">Select a trace to view spans.</p>
          ) : (
            spans.map((sp) => (
              <div
                key={sp.span_id}
                className="rounded-xl border border-[#e8e8ea] bg-white p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-[#17191d]">{sp.step}</span>
                    <span className="rounded bg-[#eeedf1] px-1.5 py-0.5 text-[10px] font-medium text-[#626773]">
                      {sp.provider}
                      {sp.model_responded ? ` · ${sp.model_responded}` : ''}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 font-mono text-[11px] text-[#626773]">
                    <span>{sp.latency_ms !== null ? `${sp.latency_ms} ms` : '-'}</span>
                    <span>
                      {sp.tokens_reported && sp.total_tokens !== null
                        ? `${sp.total_tokens} tok`
                        : '0 tok'}
                    </span>
                  </div>
                </div>
                {sp.input_redacted && (
                  <p className="mt-2 rounded bg-[#f3f3f1]/70 px-2.5 py-1.5 font-mono text-[11px] text-[#17191d]">
                    {sp.input_redacted}
                  </p>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
