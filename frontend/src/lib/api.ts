export interface BoardCard {
  order_id: string;
  status: string;
  badge: string;
  needs_decision: boolean;
  customer_id: string;
  customer_name: string | null;
  phone_masked: string | null;
  version: number;
  total_paisa: number | null;
  items_summary?: string | null;
  payment_mode: string | null;
  flags: string[];
  channel: string;
  created_at: string;
  updated_at: string;
}

export type BoardColumns = {
  new: BoardCard[];
  needs_clarification: BoardCard[];
  packed: BoardCard[];
  delivered: BoardCard[];
};

export type FulfillmentStatus = 'packed' | 'out_for_delivery' | 'delivered';

export interface DecisionItem {
  id?: number;
  decision_id?: number;
  order_id?: string | null;
  order?: {
    order_id: string;
    status: string;
    total_paisa: number;
    payment_mode?: string | null;
  } | null;
  customer_id?: string | null;
  customer?: {
    customer_id: string;
    name?: string | null;
    phone_masked?: string | null;
  } | null;
  reason?: string;
  kind?: string;
  status: string;
  flags?: string[];
  text_redacted?: string | null;
  summary?: string | null;
  created_at?: string;
}

export interface StockItem {
  sku: string;
  name: string;
  unit?: string;
  sale_unit?: string;
  stock_qty?: number;
  available_base?: number;
  available_display?: string;
  low_stock_threshold?: number;
  status: 'OK' | 'LOW' | 'OUT' | string;
  price_paisa?: number;
}

export interface DailySummary {
  day: string;
  sales_paisa: number;
  credit_paisa: number;
  cash_paisa: number;
  by_status: Record<string, number>;
  top_items: Array<{ name: string; qty: number; total_paisa?: number }>;
  tokens_by_provider: Record<string, {
    calls: number;
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
    not_reported_calls: number;
  }>;
  open_decisions?: number;
}

export interface TraceRow {
  trace_id: string;
  provider_msg_id: string | null;
  customer_pid: string | null;
  channel: string | null;
  started_at: string;
  ended_at: string | null;
  latency_ms: number | null;
  total_tokens: number | null;
  flags: string[] | null;
  git_sha: string | null;
}

export interface SpanRow {
  span_id: string;
  trace_id: string;
  parent_span_id: string | null;
  step: string;
  status: string;
  started_at: string;
  ended_at: string | null;
  latency_ms: number | null;
  provider: string;
  model_requested: string | null;
  model_responded: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  tokens_reported: boolean;
  raw_usage_json: Record<string, unknown> | null;
  input_redacted: string | null;
  output_json: unknown;
  risk_flags: string[] | null;
}

export interface OwnerHealth {
  status: string;
  db: string;
  git_sha: string;
  dirty: boolean;
  channels: string[];
  keys_present: Record<string, boolean>;
  baileys_bridge_url?: string;
}

export interface BaileysStatus {
  connected: boolean;
  qr: string | null;
  error?: string;
}

export function formatPaisa(paisa: number | null | undefined): string {
  if (paisa === null || paisa === undefined) return 'Rs 0';
  const rupees = Math.round(paisa / 100);
  return `Rs ${rupees.toLocaleString('en-PK')}`;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const ownerApi = {
  getBoard: () => apiFetch<{ columns: BoardColumns }>('/api/owner/board'),
  setOrderStatus: (orderId: string, status: FulfillmentStatus) =>
    apiFetch<{ ok: boolean }>(`/api/owner/orders/${encodeURIComponent(orderId)}/status`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    }),
  getOrderDetail: (orderId: string) =>
    apiFetch<Record<string, unknown>>(`/api/owner/orders/${encodeURIComponent(orderId)}`),
  listDecisions: (status = 'open') =>
    apiFetch<{ decisions: DecisionItem[] }>(`/api/owner/decisions?status=${encodeURIComponent(status)}`),
  approveDecision: (id: number) =>
    apiFetch<{ ok: boolean }>(`/api/owner/decisions/${id}/approve`, { method: 'POST' }),
  correctDecision: (id: number, correction: Record<string, unknown>) =>
    apiFetch<{ ok: boolean }>(`/api/owner/decisions/${id}/correct`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ correction }),
    }),
  rejectDecision: (id: number, reason: string) =>
    apiFetch<{ ok: boolean }>(`/api/owner/decisions/${id}/reject`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason }),
    }),
  replyDecision: (id: number, text: string) =>
    apiFetch<{ ok: boolean }>(`/api/owner/decisions/${id}/reply`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    }),
  getStock: () => apiFetch<{ items: StockItem[] }>('/api/owner/stock'),
  getSummary: (day?: string) =>
    apiFetch<DailySummary>(day ? `/api/owner/summary?day=${encodeURIComponent(day)}` : '/api/owner/summary'),
  listTraces: () => apiFetch<{ traces: TraceRow[] }>('/api/traces'),
  getTrace: (traceId: string) =>
    apiFetch<{ trace: TraceRow; spans: SpanRow[] }>(`/api/traces/${encodeURIComponent(traceId)}`),
  importFile: (kind: string, file: File) => {
    const form = new FormData();
    form.append('kind', kind);
    form.append('file', file);
    return apiFetch<{ ok: boolean; report: Record<string, unknown> }>('/api/owner/import', {
      method: 'POST',
      body: form,
    });
  },
  resetDemo: () => apiFetch<{ ok: boolean; reports: unknown[] }>('/api/owner/reset-demo', { method: 'POST' }),
  getHealth: () => apiFetch<OwnerHealth>('/api/owner/health'),
  getBaileysStatus: () => apiFetch<BaileysStatus>('/webhook/baileys/status'),
};
