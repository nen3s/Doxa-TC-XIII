import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Expired410View, Forbidden403View } from "@/components/StateViews";
import { LoginPage, ProtectedRoute, ROLE_HOME, useAuth } from "@/auth";
import { ManagerPage } from "@/features/manager";
import { DrhPage } from "@/features/drh";
import { RecruiterPage } from "@/features/recruiter";
import { InternalEvaluatorPage } from "@/features/internal-eval";
import { OperationalEvaluatorPage } from "@/features/op-eval";
import { CandidatePage } from "@/features/candidate";

function HomeRedirect() {
  const { user, isLoading } = useAuth();
  if (isLoading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={ROLE_HOME[user.role]} replace />;
}

function ForbiddenRoute() {
  const location = useLocation();
  const home = (location.state as { home?: string } | null)?.home ?? "/login";
  return <Forbidden403View backTo={home} />;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/c/:token" element={<CandidatePage />} />
      <Route path="/403" element={<ForbiddenRoute />} />
      <Route path="/410" element={<Expired410View />} />

      <Route
        path="/manager/*"
        element={
          <ProtectedRoute allowedRoles={["MANAGER"]}>
            <ManagerPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/drh/*"
        element={
          <ProtectedRoute allowedRoles={["DRH"]}>
            <DrhPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/recruiter/*"
        element={
          <ProtectedRoute allowedRoles={["RECRUITER"]}>
            <RecruiterPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/coordinator/*"
        element={
          <ProtectedRoute allowedRoles={["INTERNAL_EVALUATOR"]}>
            <InternalEvaluatorPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/evaluator/*"
        element={
          <ProtectedRoute allowedRoles={["OPERATIONAL_EVALUATOR"]}>
            <OperationalEvaluatorPage />
          </ProtectedRoute>
        }
      />

      <Route path="/" element={<HomeRedirect />} />
      <Route path="*" element={<HomeRedirect />} />
    </Routes>
  );
}
