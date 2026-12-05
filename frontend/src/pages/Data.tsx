import { useState } from 'react';
import { RotateCcw, Upload } from 'lucide-react';
import { ownerApi } from '@/lib/api';

const KINDS = ['products', 'stock', 'prices', 'customers', 'order_history'] as const;

export function Data() {
  const [kind, setKind] = useState<(typeof KINDS)[number]>('products');
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setMessage(null);
    try {
      const res = await ownerApi.importFile(kind, file);
      setReport(res.report);
      setMessage(`Imported ${kind} successfully.`);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'Import failed');
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const res = await ownerApi.resetDemo();
      setReport({ reports: res.reports });
      setMessage('Demo database reset and re-seeded.');
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'Reset failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e8e8ea] pb-4">
        <div>
          <h1 className="text-base font-semibold text-[#17191d]">Catalog &amp; Demo Data</h1>
          <p className="text-xs text-[#626773]">
            Upload updated CSV/JSONL files or reset the database back to seed state.
          </p>
        </div>

        <button
          type="button"
          disabled={busy}
          onClick={() => void handleReset()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100 disabled:opacity-50"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset Demo
        </button>
      </div>

      <form
        onSubmit={handleUpload}
        className="max-w-lg space-y-3 rounded-xl border border-[#e8e8ea] bg-white p-4 text-xs"
      >
        <label className="block">
          <span className="font-medium text-[#626773]">Dataset Kind</span>
          <select
            value={kind}
            onChange={(e) => setKind(e.target.value as (typeof KINDS)[number])}
            className="mt-1 w-full rounded-lg border border-[#e8e8ea] bg-white px-3 py-2 outline-none focus:border-[#465439]"
          >
            {KINDS.map((k) => (
              <option key={k} value={k}>
                {k}
              </option>
            ))}
          </select>
        </label>

        <label className="block">
          <span className="font-medium text-[#626773]">CSV / JSONL File</span>
          <input
            type="file"
            accept=".csv,.jsonl,.json"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="mt-1 block w-full text-xs text-[#626773]"
          />
        </label>

        <button
          type="submit"
          disabled={!file || busy}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#465439] px-4 py-2 font-medium text-white hover:bg-[#38442e] disabled:opacity-50"
        >
          <Upload className="h-3.5 w-3.5" />
          Import File
        </button>
      </form>

      {message && <p className="text-xs font-medium text-[#17191d]">{message}</p>}

      {report && (
        <pre className="overflow-x-auto rounded-xl border border-[#e8e8ea] bg-[#f3f3f1]/70 p-4 font-mono text-[11px] text-[#17191d]">
          {JSON.stringify(report, null, 2)}
        </pre>
      )}
    </div>
  );
}
