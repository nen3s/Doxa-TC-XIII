import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import type { Role } from "@/api/enums";
import { useAuth } from "./AuthContext";
import { Forbidden403View, PageLoadingState } from "@/components/StateViews";

interface ProtectedRouteProps {
  allowedRoles: Role[];
  children: ReactNode;
}

export function ProtectedRoute({ allowedRoles, children }: ProtectedRouteProps) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return <PageLoadingState label="Vérification de votre session…" />;
  }
  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }
  if (!allowedRoles.includes(user.role)) {
    return (
      <div className="min-h-screen bg-[#f7f9fb] p-8">
        <Forbidden403View
          title="Accès non autorisé à cet espace"
          description={`Votre rôle actuel (${user.role}) n'a pas accès à cette page. Changez de compte ou revenez à votre espace dédié.`}
        />
      </div>
    );
  }
  return <>{children}</>;
}
