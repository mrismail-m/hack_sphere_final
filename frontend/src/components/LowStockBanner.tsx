import { AlertTriangle, X } from 'lucide-react';

interface LowStockBannerProps {
  message: string | null;
  onDismiss: () => void;
  onNavigateStock: () => void;
}

export function LowStockBanner({ message, onDismiss, onNavigateStock }: LowStockBannerProps) {
  if (!message) return null;

  return (
    <div className="flex items-center justify-between gap-3 border-b border-amber-200 bg-amber-50/95 px-4 py-2 text-xs text-amber-900">
      <div className="flex items-center gap-2">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600" />
        <span className="font-medium">{message}</span>
        <button
          type="button"
          onClick={onNavigateStock}
          className="ml-1 font-semibold underline decoration-amber-400 underline-offset-2 hover:text-amber-950"
        >
          View Stock
        </button>
      </div>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss alert"
        className="rounded p-0.5 text-amber-700 hover:bg-amber-100"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
