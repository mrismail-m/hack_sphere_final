import { useEffect, useState } from 'react';

export interface SseEvent {
  type: string;
  payload: Record<string, unknown>;
}

const EVENT_TYPES = [
  'order_updated',
  'decision_created',
  'decision_resolved',
  'stock_changed',
  'low_stock',
  'send_failed',
  'data_imported',
  'demo_reset',
];

export function useEventStream(onEvent: (event: SseEvent) => void): { connected: boolean } {
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const source = new EventSource('/api/events');
    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);

    const listeners: Array<[string, EventListener]> = EVENT_TYPES.map((type) => {
      const handler: EventListener = (raw) => {
        const msg = raw as MessageEvent<string>;
        let payload: Record<string, unknown> = {};
        try {
          payload = JSON.parse(msg.data || '{}') as Record<string, unknown>;
        } catch {
          payload = {};
        }
        onEvent({ type, payload });
      };
      source.addEventListener(type, handler);
      return [type, handler];
    });

    return () => {
      for (const [type, handler] of listeners) {
        source.removeEventListener(type, handler);
      }
      source.close();
      setConnected(false);
    };
  }, [onEvent]);

  return { connected };
}
