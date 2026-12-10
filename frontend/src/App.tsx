import { useEffect, useState } from "react";
import { apiClient } from "./api/client";
import { Layout, type SectionId } from "./components/Layout";
import { AnomalyMonitoring } from "./pages/AnomalyMonitoring";
import { CustomerAnalytics } from "./pages/CustomerAnalytics";
import { DemandForecasting } from "./pages/DemandForecasting";
import { ExecutiveOverview } from "./pages/ExecutiveOverview";
import { InventoryManagement } from "./pages/InventoryManagement";
import { ModelPerformance } from "./pages/ModelPerformance";
import { SalesAnalytics } from "./pages/SalesAnalytics";
import { SupplyChainAnalytics } from "./pages/SupplyChainAnalytics";

export function App() {
  const [activeSection, setActiveSection] = useState<SectionId>("executive");
  const [apiStatus, setApiStatus] = useState<"ok" | "degraded" | "offline">("offline");

  useEffect(() => {
    void apiClient
      .getHealth()
      .then((res) => setApiStatus(res.status))
      .catch(() => setApiStatus("offline"));
  }, []);

  const renderPage = () => {
    switch (activeSection) {
      case "executive":
        return <ExecutiveOverview />;
      case "sales":
        return <SalesAnalytics />;
      case "customers":
        return <CustomerAnalytics />;
      case "forecasting":
        return <DemandForecasting />;
      case "inventory":
        return <InventoryManagement />;
      case "supply-chain":
        return <SupplyChainAnalytics />;
      case "anomalies":
        return <AnomalyMonitoring />;
      case "models":
        return <ModelPerformance />;
    }
  };

  return (
    <Layout
      activeSection={activeSection}
      onSelectSection={setActiveSection}
      apiStatus={apiStatus}
    >
      {renderPage()}
    </Layout>
  );
}