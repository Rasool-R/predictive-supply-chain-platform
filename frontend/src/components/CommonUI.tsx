import type { ReactNode } from "react";

export function formatCurrency(value: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "BRL",
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatNumber(value: number, decimals = 0): string {
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

export function KpiCard({
  label,
  value,
  subtext,
}: {
  label: string;
  value: string;
  subtext?: string;
}) {
  return (
    <div className="kpi-card">
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {subtext && <div className="kpi-sub">{subtext}</div>}
    </div>
  );
}

export function LayerBadge({
  layer,
}: {
  layer: "observed" | "predicted" | "recommendation";
}) {
  const cls =
    layer === "observed"
      ? "badge badge-observed"
      : layer === "predicted"
        ? "badge badge-predicted"
        : "badge badge-recommendation";
  return <span className={cls}>{layer}</span>;
}

export function ProvenanceBadge({ provenance }: { provenance: string }) {
  const isSynthetic = provenance.includes("synthetic");
  return (
    <span className={isSynthetic ? "badge badge-synthetic" : "badge badge-observed"}>
      {isSynthetic ? "Synthetic Simulation" : "Observed Real Data"}
    </span>
  );
}

export function RiskBadge({ level }: { level: string }) {
  const upper = level.toUpperCase();
  const cls =
    upper === "HIGH" || upper === "REORDER"
      ? "badge badge-high"
      : upper === "MEDIUM" || upper === "REDUCE_ORDER"
        ? "badge badge-medium"
        : "badge badge-low";
  return <span className={cls}>{upper}</span>;
}

export function LoadingState({ message = "Loading live API data..." }: { message?: string }) {
  return <div className="state-box">{message}</div>;
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="state-box error">
      <p style={{ margin: "0 0 10px", fontWeight: 600 }}>Unable to load data</p>
      <p style={{ margin: "0 0 12px", fontSize: "0.86rem" }}>{message}</p>
      {onRetry && (
        <button type="button" className="btn-secondary" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function SectionHeader({
  title,
  subtitle,
  badges,
}: {
  title: string;
  subtitle: string;
  badges?: ReactNode;
}) {
  return (
    <div className="page-header">
      <div>
        <h2>{title}</h2>
        <p className="page-subtitle">{subtitle}</p>
      </div>
      {badges && <div className="badge-row">{badges}</div>}
    </div>
  );
}