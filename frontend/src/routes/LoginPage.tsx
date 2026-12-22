import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Eye, EyeOff, Lock, Mail, ShieldCheck, Sparkles, UserCheck } from "lucide-react";
import { DEMO_MODE, USE_MOCKS } from "@/api/client";
import { ROLE_LABELS, type Role } from "@/api/enums";
import { DEMO_USERS } from "@/api/mockStore";
import { getRoleHome, useAuth } from "@/auth";
import { DoxaMark, TopoPattern } from "@/components/DoxaLogo";
import { useToast } from "@/hooks";

const DEMO_ROLES: Array<Exclude<Role, "CANDIDATE">> = [
  "MANAGER",
  "DRH",
  "RECRUITER",
  "INTERNAL_EVALUATOR",
  "OPERATIONAL_EVALUATOR",
];

export function LoginPage() {
  const { login, switchDemoRole } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState(DEMO_MODE ? DEMO_USERS.MANAGER.email : "");
  const [password, setPassword] = useState(DEMO_MODE ? "demo1234" : "");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password.trim()) {
      setError("Veuillez saisir votre adresse e-mail et votre mot de passe.");
      return;
    }
    setSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      navigate(getRoleHome(user.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Identifiants invalides.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemo = (role: Exclude<Role, "CANDIDATE">) => {
    const user = switchDemoRole(role);
    toast({
      title: `Connecté en tant que ${ROLE_LABELS[role]}`,
      description: `${user.full_name} — ${USE_MOCKS ? "données de démonstration locales" : "API connectée"}`,
      variant: "info",
    });
    navigate(getRoleHome(role), { replace: true });
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#f7f9fb] lg:flex-row">
      {/* Left Panel — Figma 124:859 */}
      <section className="doxa-sidebar-bg relative flex flex-col justify-between overflow-hidden border-dashed border-[#b7d4e6]/25 px-8 py-10 text-white lg:w-1/2 lg:border-r lg:px-12 lg:py-12">
        <div className="relative z-10 flex items-center gap-2.5">
          <DoxaMark />
          <span className="text-xl font-semibold lowercase tracking-[-0.5px]">doxa</span>
        </div>

        <div className="relative z-10 my-10 max-w-lg space-y-5 lg:my-0">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-xs font-medium uppercase tracking-[1.2px] text-[#b7d4e6]">
            <ShieldCheck className="size-3.5" />
            Espace interne
          </span>
          <h1 className="text-3xl font-semibold leading-tight tracking-[-0.9px] text-white sm:text-4xl">
            Le recrutement, de la
            <br />
            demande à la décision.
          </h1>
          <p className="max-w-md text-sm leading-relaxed text-[#b7d4e6]/90">
            Suivez vos recrutements et coordonnez vos décisions dans un espace partagé.
          </p>
        </div>

        <div className="relative z-10 space-y-5">
          <TopoPattern className="h-24 w-full opacity-60 sm:h-28" />
          <div className="border-t border-white/10 pt-4">
            <p className="text-xs font-medium uppercase tracking-[1.2px] text-[#b7d4e6]/75">
              — DOXA / PILOTAGE DU RECRUTEMENT
            </p>
          </div>
        </div>
      </section>

      {/* Right Panel — Figma 124:887 */}
      <main className="flex flex-1 flex-col justify-between px-6 py-10 sm:px-12 lg:w-1/2">
        <div className="mx-auto flex w-full max-w-[448px] flex-1 flex-col justify-center gap-5 py-4">
          <div className="space-y-1">
            <p className="text-xs font-semibold uppercase tracking-[1.2px] text-[#1e5a6e]">
              Authentification
            </p>
            <h2 className="text-[28px] font-semibold leading-9 tracking-[-0.25px] text-[#0d2b45]">
              Connexion
            </h2>
            <p className="text-sm text-[#5b6b7a]">
              Connectez-vous avec votre compte professionnel pour retrouver votre espace Doxa.
            </p>
          </div>

          <form
            onSubmit={handleSubmit}
            className="space-y-4 rounded-2xl border border-[#e2e8f0] bg-white p-6 doxa-card-shadow"
          >
            <div className="space-y-1.5">
              <label htmlFor="login-email" className="block text-sm font-medium text-[#0d2b45]">
                Adresse e-mail professionnelle
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-[#5b6b7a]" />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="nom@entreprise.fr"
                  className="h-11 w-full rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] pl-10 pr-4 text-sm text-[#0d2b45] outline-none transition-colors placeholder:text-[#5b6b7a]/70 focus:border-[#1e5a6e] focus:bg-white focus:ring-2 focus:ring-[#1e5a6e]/15"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label htmlFor="login-password" className="block text-sm font-medium text-[#0d2b45]">
                  Mot de passe
                </label>
                <button
                  type="button"
                  onClick={() =>
                    toast({
                      title: "Réinitialisation gérée par la DSI",
                      description: "En mode démo, utilisez les comptes rapides ci-dessous.",
                      variant: "info",
                    })
                  }
                  className="text-xs font-medium text-[#1e5a6e] hover:underline"
                >
                  Mot de passe oublié ?
                </button>
              </div>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-[#5b6b7a]" />
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Saisissez votre mot de passe"
                  className="h-11 w-full rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] pl-10 pr-11 text-sm text-[#0d2b45] outline-none transition-colors placeholder:text-[#5b6b7a]/70 focus:border-[#1e5a6e] focus:bg-white focus:ring-2 focus:ring-[#1e5a6e]/15"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-md p-1 text-[#5b6b7a] hover:bg-slate-100 hover:text-[#0d2b45]"
                  aria-label={showPassword ? "Masquer le mot de passe" : "Afficher le mot de passe"}
                >
                  {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              </div>
            </div>

            {error && (
              <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-[#1e5a6e] px-4 text-sm font-medium text-white transition-colors hover:bg-[#17495a] disabled:opacity-60"
            >
              {submitting ? "Connexion…" : "Se connecter"}
              <ArrowRight className="size-4" />
            </button>
          </form>

          {DEMO_MODE && (
            <div className="rounded-2xl border border-[#e2e8f0] bg-white p-4 doxa-card-shadow">
              <div className="mb-2.5 flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0d2b45]">
                  <Sparkles className="size-3.5 text-[#1e5a6e]" />
                  Comptes démo rapides (6 rôles)
                </span>
                {USE_MOCKS && (
                  <span className="rounded-full bg-[#e6f0f5] px-2 py-0.5 text-[10px] font-semibold text-[#1e5a6e]">
                    Mock actif
                  </span>
                )}
              </div>
              <div className="grid grid-cols-2 gap-2">
                {DEMO_ROLES.map((role) => (
                  <button
                    key={role}
                    type="button"
                    onClick={() => handleDemo(role)}
                    className="flex flex-col items-start rounded-xl border border-[#e2e8f0] bg-[#f7f9fb] px-3 py-2 text-left transition-colors hover:border-[#1e5a6e]/40 hover:bg-[#e6f0f5]/50"
                  >
                    <span className="text-xs font-semibold text-[#0d2b45]">{ROLE_LABELS[role]}</span>
                    <span className="text-[11px] text-[#5b6b7a]">{DEMO_USERS[role].full_name}</span>
                  </button>
                ))}
                <Link
                  to="/c/demo-sarah"
                  className="flex flex-col items-start rounded-xl border border-[#6ba7a0]/50 bg-[#6ba7a0]/10 px-3 py-2 text-left transition-colors hover:bg-[#6ba7a0]/20"
                >
                  <span className="text-xs font-semibold text-[#0d2b45]">Candidat (magic link)</span>
                  <span className="text-[11px] text-[#1e5a6e]">Sarah · sans compte</span>
                </Link>
              </div>
            </div>
          )}

          {/* Candidate callout — Figma 124:928 */}
          <div className="flex items-start gap-4 rounded-2xl border border-[#1e5a6e]/15 bg-[#b7d4e6]/30 p-4">
            <div className="flex size-9 shrink-0 items-center justify-center rounded-xl border border-[#1e5a6e]/15 bg-white text-[#1e5a6e]">
              <UserCheck className="size-4" />
            </div>
            <div>
              <p className="text-sm font-semibold text-[#0d2b45]">Vous êtes candidat ?</p>
              <p className="text-xs font-medium text-[#5b6b7a]">
                Suivez votre candidature via le lien reçu par e-mail (aucun compte requis).{" "}
                <Link to="/c/demo-sarah" className="text-[#1e5a6e] underline underline-offset-2">
                  Aperçu démo
                </Link>
              </p>
            </div>
          </div>
        </div>

        <footer className="mx-auto flex w-full max-w-[448px] items-center justify-between pt-4 text-xs font-medium text-[#5b6b7a]">
          <span>Doxa — Plateforme de recrutement</span>
          <button
            type="button"
            onClick={() =>
              toast({
                title: "Support Doxa",
                description: "Contactez l'équipe RH à recrutement@doxa.dz.",
                variant: "info",
              })
            }
            className="text-[#1e5a6e] hover:underline"
          >
            Besoin d&apos;aide ?
          </button>
        </footer>
      </main>
    </div>
  );
}
