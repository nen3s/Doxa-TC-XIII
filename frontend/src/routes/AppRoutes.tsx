import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import { AppShell } from "@/components/AppShell";
import { EmptyState, Expired410View, Forbidden403View } from "@/components/StateViews";
import { LoginPage, ProtectedRoute, ROLE_HOME, useAuth } from "@/auth";

function SpacePlaceholder({ title, description }: { title: string; description: string }) {
  return (
    <AppShell title={title}>
      <EmptyState title={title} description={description} />
    </AppShell>
  );
}

function CandidatePlaceholder() {
  const { token } = useParams();
  return (
    <div className="min-h-screen bg-slate-50 p-4">
      <div className="mx-auto max-w-lg pt-10">
        <EmptyState
          title="Espace Candidat (lien magique)"
          description={`Token détecté : ${token ?? "inconnu"}. La mini-page mobile-first sera ajoutée dans la branche Candidat.`}
        />
      </div>
    </div>
  );
}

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
      <Route path="/c/:token" element={<CandidatePlaceholder />} />
      <Route path="/403" element={<ForbiddenRoute />} />
      <Route path="/410" element={<Expired410View />} />

      <Route
        path="/manager/*"
        element={
          <ProtectedRoute allowedRoles={["MANAGER"]}>
            <SpacePlaceholder
              title="Espace Manager"
              description="Expression de besoin, critères de grille et double validation finale."
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/drh/*"
        element={
          <ProtectedRoute allowedRoles={["DRH"]}>
            <SpacePlaceholder
              title="Espace DRH"
              description="Examen des demandes, validation stratégie, décision finale et journal d'audit."
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/recruiter/*"
        element={
          <ProtectedRoute allowedRoles={["RECRUITER"]}>
            <SpacePlaceholder
              title="Espace Recruteur"
              description="Portefeuille multi-offres, fiches versionnées, présélection et clôture d'offre."
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/coordinator/*"
        element={
          <ProtectedRoute allowedRoles={["INTERNAL_EVALUATOR"]}>
            <SpacePlaceholder
              title="Espace Évaluateur interne"
              description="Calendrier global, assignation par compétence et reprogrammation."
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/evaluator/*"
        element={
          <ProtectedRoute allowedRoles={["OPERATIONAL_EVALUATOR"]}>
            <SpacePlaceholder
              title="Espace Évaluateur opérationnel"
              description="Agenda des entretiens, grille figée et questions suggérées."
            />
          </ProtectedRoute>
        }
      />

      <Route path="/" element={<HomeRedirect />} />
      <Route path="*" element={<HomeRedirect />} />
    </Routes>
  );
}
