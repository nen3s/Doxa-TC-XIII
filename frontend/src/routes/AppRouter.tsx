import { BrowserRouter, Navigate, Route, Routes, useParams } from "react-router-dom";
import { ProtectedRoute, getRoleHome, useAuth } from "@/auth";
import { AiDrawerHost } from "@/features/ai-assistant/AiDrawerHost";
import { LoginPage } from "./LoginPage";
import { SpacePlaceholder } from "./SpacePlaceholder";
import { DoxaMark, PageLoadingState } from "@/components";

function RootRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <PageLoadingState />;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={getRoleHome(user.role)} replace />;
}

function CandidatePlaceholder() {
  const { token } = useParams();
  return (
    <div className="min-h-screen bg-[#f7f9fb] px-4 py-8">
      <div className="mx-auto max-w-md space-y-4">
        <div className="flex items-center gap-2.5">
          <DoxaMark />
          <span className="text-lg font-semibold lowercase text-[#0d2b45]">doxa</span>
        </div>
        <div className="rounded-2xl border border-[#e2e8f0] bg-white p-6 doxa-card-shadow">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#1e5a6e]">
            Espace Candidat · Sans compte
          </p>
          <h1 className="mt-1 text-xl font-semibold text-[#0d2b45]">Suivi de candidature</h1>
          <p className="mt-2 text-sm text-[#5b6b7a]">
            Token actif : <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">{token}</code>.
            Aucun assistant IA n&apos;est rendu sur cette page. La vue mobile complète sera livrée dans{" "}
            <code>feat/frontend-candidate</code>.
          </p>
        </div>
      </div>
    </div>
  );
}

export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<RootRedirect />} />
        <Route path="/login" element={<LoginPage />} />

        {/* Public candidate magic-link routes (alias both /c/:token and backend /candidate/magic/:token) */}
        <Route path="/c/:token" element={<CandidatePlaceholder />} />
        <Route path="/candidate/magic/:token" element={<CandidatePlaceholder />} />

        {/* 5 Protected internal spaces */}
        <Route
          path="/manager/*"
          element={
            <ProtectedRoute allowedRoles={["MANAGER"]}>
              <SpacePlaceholder
                spaceLabel="Espace Manager"
                title="Mes demandes"
                description="Exprimez vos besoins, proposez les critères d'évaluation et participez à la validation finale."
                branchName="feat/frontend-manager"
              />
            </ProtectedRoute>
          }
        />
        <Route
          path="/drh/*"
          element={
            <ProtectedRoute allowedRoles={["DRH"]}>
              <SpacePlaceholder
                spaceLabel="Espace DRH"
                title="Tableau de bord DRH"
                description="Examinez les demandes, validez les stratégies, arbitrez les décisions finales et consultez l'audit."
                branchName="feat/frontend-drh"
              />
            </ProtectedRoute>
          }
        />
        <Route
          path="/recruiter/*"
          element={
            <ProtectedRoute allowedRoles={["RECRUITER"]}>
              <SpacePlaceholder
                spaceLabel="Espace Recruteur"
                title="Portefeuille d'offres"
                description="Gérez vos fiches versionnées, la présélection assistée par RAG et la clôture des offres."
                branchName="feat/frontend-recruiter"
              />
            </ProtectedRoute>
          }
        />
        <Route
          path="/coordinator/*"
          element={
            <ProtectedRoute allowedRoles={["INTERNAL_EVALUATOR"]}>
              <SpacePlaceholder
                spaceLabel="Espace Évaluateur interne"
                title="Calendrier des entretiens"
                description="Planifiez et reprogrammez les entretiens en exclusivité et traitez les compléments demandés."
                branchName="feat/frontend-coordinator"
              />
            </ProtectedRoute>
          }
        />
        <Route
          path="/evaluator/*"
          element={
            <ProtectedRoute allowedRoles={["OPERATIONAL_EVALUATOR"]}>
              <SpacePlaceholder
                spaceLabel="Espace Évaluateur opérationnel"
                title="Mon agenda"
                description="Consultez vos entretiens assignés, remplissez la grille figée et signalez vos indisponibilités."
                branchName="feat/frontend-evaluator"
              />
            </ProtectedRoute>
          }
        />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <AiDrawerHost />
    </BrowserRouter>
  );
}
