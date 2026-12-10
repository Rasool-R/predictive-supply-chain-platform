import type { ReactNode } from "react";

export type SectionId =
  | "executive"
  | "sales"
  | "customers"
  | "forecasting"
  | "inventory"
  | "supply-chain"
  | "anomalies"
  | "models";

const NAV_ITEMS: Array<{ id: SectionId; label: string }> = [
  { id: "executive", label: "Executive Overview" },
  { id: "sales", label: "Sales Analytics" },
  { id: "customers", label: "Customer Analytics" },
  { id: "forecasting", label: "Demand Forecasting" },
  { id: "inventory", label: "Inventory Management" },
  { id: "supply-chain", label: "Supply Chain Analytics" },
  { id: "anomalies", label: "Anomaly Monitoring" },
  { id: "models", label: "Model Performance" },
];

interface LayoutProps {
  activeSection: SectionId;
  onSelectSection: (section: SectionId) => void;
  apiStatus: "ok" | "degraded" | "offline";
  children: ReactNode;
}

export function Layout({
  activeSection,
  onSelectSection,
  apiStatus,
  children,
}: LayoutProps) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <h1>Supply Chain Intelligence</h1>
          <p>Predictive Analytics Platform</p>
        </div>
        {NAV_ITEMS.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`nav-button ${activeSection === item.id ? "active" : ""}`}
            onClick={() => onSelectSection(item.id)}
          >
            {item.label}
          </button>
        ))}
        <div className="sidebar-footer">
          <div>
            API Status:{" "}
            <strong
              style={{
                color:
                  apiStatus === "ok"
                    ? "#4ade80"
                    : apiStatus === "degraded"
                      ? "#fbbf24"
                      : "#f87171",
              }}
            >
              {apiStatus.toUpperCase()}
            </strong>
          </div>
          <div style={{ marginTop: 4 }}>Olist Active Window: 2017-01 to 2018-08</div>
        </div>
      </aside>
      <main className="main-content">{children}</main>
    </div>
  );
}