import { useEffect, useState } from 'react';
import { type BaileysStatus, ownerApi, type OwnerHealth } from '@/lib/api';

export function Health() {
  const [health, setHealth] = useState<OwnerHealth | null>(null);
  const [baileys, setBaileys] = useState<BaileysStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    ownerApi
      .getHealth()
      .then((res) => {
        setHealth(res);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load health'));

    ownerApi
      .getBaileysStatus()
      .then((res) => setBaileys(res))
      .catch(() => setBaileys({ connected: false, qr: null, error: 'Bridge unreachable' }));
  }, []);

  return (
    <div className="space-y-5 p-5">
      <div className="border-b border-[#e8e8ea] pb-4">
        <h1 className="text-base font-semibold text-[#17191d]">System Health</h1>
        <p className="text-xs text-[#626773]">
          Database, LLM keys, Baileys WhatsApp bridge, and repository state.
        </p>
      </div>

      {error && <p className="text-xs text-rose-600">{error}</p>}

      {health && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-[#e8e8ea] bg-white p-4 text-xs">
            <h2 className="font-semibold text-[#17191d]">Backend &amp; Git</h2>
            <dl className="mt-3 space-y-2">
              <div className="flex justify-between">
                <dt className="text-[#626773]">Database</dt>
                <dd className="font-semibold text-emerald-700">{health.db}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#626773]">Git SHA</dt>
                <dd className="flex items-center gap-1.5 font-mono">
                  <span>{health.git_sha}</span>
                  {health.dirty && (
                    <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700">
                      DIRTY
                    </span>
                  )}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#626773]">Channels</dt>
                <dd className="font-mono">{health.channels.join(', ')}</dd>
              </div>
            </dl>
          </div>

          <div className="rounded-xl border border-[#e8e8ea] bg-white p-4 text-xs">
            <h2 className="font-semibold text-[#17191d]">API Keys &amp; Baileys Bridge</h2>
            <dl className="mt-3 space-y-2">
              {Object.entries(health.keys_present).map(([k, present]) => (
                <div key={k} className="flex justify-between">
                  <dt className="capitalize text-[#626773]">{k}</dt>
                  <dd className={present ? 'font-semibold text-emerald-700' : 'text-[#626773]'}>
                    {present ? 'Configured' : 'Missing'}
                  </dd>
                </div>
              ))}
              <div className="flex justify-between border-t border-[#e8e8ea] pt-2">
                <dt className="text-[#626773]">Baileys WhatsApp</dt>
                <dd className={baileys?.connected ? 'font-semibold text-emerald-700' : 'text-amber-700'}>
                  {baileys?.connected ? 'Connected' : 'Disconnected'}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      )}
    </div>
  );
}
