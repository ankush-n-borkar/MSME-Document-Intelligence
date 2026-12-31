import React from 'react';
import { formatConfidence, getConfidenceBadgeClass } from '@/utils/formatters';

interface ConfidenceBadgeProps {
  score: number | null | undefined;
  showBar?: boolean;
}

export const ConfidenceBadge: React.FC<ConfidenceBadgeProps> = ({ score, showBar = false }) => {
  if (score === null || score === undefined) {
    return <span className="text-xs text-slate-400">—</span>;
  }

  const badgeClass = getConfidenceBadgeClass(score);
  const formatted = formatConfidence(score);
  const pct = Math.round(score * 100);

  return (
    <div className="inline-flex items-center gap-2">
      <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold border ${badgeClass}`}>
        {formatted}
      </span>
      {showBar && (
        <div className="w-16 h-1.5 bg-slate-100 rounded-full overflow-hidden">
          <div
            className={`h-full rounded-full ${
              score >= 0.95
                ? 'bg-emerald-500'
                : score >= 0.90
                ? 'bg-blue-500'
                : score >= 0.80
                ? 'bg-amber-500'
                : 'bg-rose-500'
            }`}
            style={{ width: `${pct}%` }}
          />
        </div>
      )}
    </div>
  );
};
