import { Navigate, Route, Routes } from "react-router-dom";
import { Box, CircularProgress } from "@mui/material";
import { useAuth } from "@/auth/AuthContext";
import AppLayout from "@/layout/AppLayout";
import LoginPage from "@/pages/LoginPage";
import DashboardPage from "@/pages/DashboardPage";
import { CustomersPage, InstrumentsPage, InterventionsPage, MassesPage, SitesPage, TechniciansPage } from "@/pages/registryPages";
import CalibrationsPage from "@/pages/CalibrationsPage";
import CalibrationEditorPage from "@/pages/CalibrationEditorPage";
import ReportsPage from "@/pages/ReportsPage";
import DeadlinesPage from "@/pages/DeadlinesPage";
import AuditPage from "@/pages/AuditPage";
import ImportPage from "@/pages/ImportPage";
import UsersPage from "@/pages/UsersPage";

export default function App() {
  const { user, loading } = useAuth();
  if (loading) {
    return <Box sx={{ display: "grid", placeItems: "center", height: "100vh" }}><CircularProgress /></Box>;
  }
  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="customers" element={<CustomersPage />} />
        <Route path="sites" element={<SitesPage />} />
        <Route path="instruments" element={<InstrumentsPage />} />
        <Route path="masses" element={<MassesPage />} />
        <Route path="technicians" element={<TechniciansPage />} />
        <Route path="interventions" element={<InterventionsPage />} />
        <Route path="calibrations" element={<CalibrationsPage />} />
        <Route path="calibrations/:id" element={<CalibrationEditorPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="deadlines" element={<DeadlinesPage />} />
        <Route path="audit" element={<AuditPage />} />
        <Route path="import" element={<ImportPage />} />
        <Route path="admin/users" element={<UsersPage />} />
        <Route path="login" element={<Navigate to="/" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
