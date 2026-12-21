import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight, ChevronDown, Eye, EyeOff, Lock, Mail } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";
import { DEMO_MODE } from "@/api/client";
import type { Role } from "@/api/enums";
import { DEMO_ACCOUNTS } from "@/api/mocks";
import { DoxaLogo, TopographicLines } from "@/components/DoxaBrand";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ROLE_HOME } from "./constants";
import { useAuth } from "./AuthContext";

const loginSchema = z.object({
  email: z.string().email("Adresse e-mail invalide"),
  password: z.string().min(1, "Mot de passe requis"),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login, loginDemo } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  async function onSubmit(values: LoginFormValues) {
    setServerError(null);
    try {
      const user = await login(values.email, values.password);
      navigate(ROLE_HOME[user.role], { replace: true });
    } catch (err) {
      setServerError(
        err instanceof Error ? err.message : "Impossible de se connecter. Vérifiez vos identifiants.",
      );
    }
  }

  function handleDemoLogin(role: Role) {
    const user = loginDemo(role);
    navigate(ROLE_HOME[user.role], { replace: true });
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#f7f9fb] lg:flex-row">
      {/* Left hero panel — Deep Ocean #0d2b45 */}
      <aside
        className="relative flex flex-col justify-between overflow-hidden border-b border-dashed border-[#b7d4e6]/25 bg-[#0d2b45] px-8 py-10 text-white lg:w-1/2 lg:border-b-0 lg:border-r lg:px-12 lg:py-12"
        style={{
          backgroundImage:
            "radial-gradient(circle at 100% 100%, rgba(30, 90, 110, 0.45) 0%, rgba(30, 90, 110, 0) 65%)",
        }}
      >
        {/* Topographic contour lines spanning bottom-right */}
        <TopographicLines className="pointer-events-none absolute right-0 bottom-12 left-0 h-56 w-full opacity-95" />

        <div className="relative z-10">
          <DoxaLogo size="lg" />
        </div>

        <div className="relative z-10 my-12 max-w-[460px] space-y-5">
          <div className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[11px] font-medium tracking-[1.2px] text-[#b7d4e6] uppercase">
            <Lock className="h-3 w-3" />
            ESPACE INTERNE
          </div>

          <h1 className="text-[36px] leading-[1.12] font-semibold tracking-[-0.025em] text-white sm:text-[42px]">
            Le recrutement,
            <br />
            de la demande
            <br />
            à la décision.
          </h1>

          <p className="max-w-sm text-[14px] leading-[22px] text-[#b7d4e6]/90">
            Suivez vos recrutements et coordonnez vos décisions dans un espace partagé.
          </p>
        </div>

        <div className="relative z-10 border-t border-white/10 pt-4">
          <p className="text-[11px] font-medium tracking-[1.2px] text-[#b7d4e6]/75 uppercase">
            — DOXA / PILOTAGE DU RECRUTEMENT
          </p>
        </div>
      </aside>

      {/* Right form panel */}
      <main className="flex flex-1 flex-col justify-between px-6 py-10 sm:px-12 lg:px-16 lg:py-12">
        <div className="mx-auto my-auto w-full max-w-[420px] space-y-5">
          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold tracking-[1.2px] text-[#1e5a6e] uppercase">
              AUTHENTIFICATION
            </p>
            <h2 className="text-[30px] leading-[36px] font-semibold tracking-[-0.02em] text-[#0d2b45]">
              Connexion
            </h2>
            <p className="text-[14px] leading-[22px] text-[#5b6b7a]">
              Connectez-vous avec votre compte professionnel pour retrouver votre espace Doxa.
            </p>
          </div>

          <div className="rounded-[16px] border border-[#e2e8f0] bg-white p-6 shadow-[0_4px_24px_-8px_rgba(13,43,69,0.08)]">
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="email" className="text-[13px] font-medium text-[#0d2b45]">
                  Adresse e-mail professionnelle
                </Label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-[#5b6b7a]" />
                  <Input
                    id="email"
                    type="email"
                    placeholder="nom@entreprise.fr"
                    autoComplete="email"
                    className="h-11 rounded-[12px] border-[#e2e8f0] bg-[#f7f9fb] pl-10 text-sm text-[#0d2b45] placeholder:text-[#5b6b7a]"
                    {...register("email")}
                  />
                </div>
                {errors.email && <p className="text-xs text-red-600">{errors.email.message}</p>}
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <Label htmlFor="password" className="text-[13px] font-medium text-[#0d2b45]">
                    Mot de passe
                  </Label>
                  <span className="text-xs font-medium text-[#1e5a6e]">Mot de passe oublié ?</span>
                </div>
                <div className="relative">
                  <Lock className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-[#5b6b7a]" />
                  <Input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    placeholder="Saisissez votre mot de passe"
                    autoComplete="current-password"
                    className="h-11 rounded-[12px] border-[#e2e8f0] bg-[#f7f9fb] pr-10 pl-10 text-sm text-[#0d2b45] placeholder:text-[#5b6b7a]"
                    {...register("password")}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    className="absolute top-3 right-3 text-[#5b6b7a] hover:text-[#0d2b45]"
                    aria-label="Afficher le mot de passe"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {errors.password && (
                  <p className="text-xs text-red-600">{errors.password.message}</p>
                )}
              </div>

              {serverError && (
                <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {serverError}
                </div>
              )}

              <Button
                type="submit"
                disabled={isSubmitting}
                className="h-11 w-full rounded-[12px] bg-[#1e5a6e] text-sm font-medium text-white hover:bg-[#164656]"
              >
                {isSubmitting ? "Connexion..." : "Se connecter"}
                <ArrowRight className="ml-2 h-4 w-4" />
              </Button>
            </form>
          </div>

          <div className="flex items-start gap-3 rounded-[12px] border border-[#dce5ee] bg-[#e9eff5]/75 px-4 py-3 text-xs">
            <Mail className="mt-0.5 h-4 w-4 shrink-0 text-[#5b6b7a]" />
            <div>
              <p className="font-semibold text-[#0d2b45]">Vous êtes candidat ?</p>
              <p className="text-[#5b6b7a]">
                Suivez votre candidature via le lien reçu par e-mail.
              </p>
            </div>
          </div>

          {DEMO_MODE && demoOpen && (
            <div className="space-y-2 rounded-[12px] border border-[#e2e8f0] bg-white p-3.5 shadow-xs">
              <p className="text-center text-[11px] font-medium text-[#5b6b7a]">
                Accès rapide démo (sans backend)
              </p>
              <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
                {DEMO_ACCOUNTS.map((acc) => (
                  <Button
                    key={acc.role}
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => handleDemoLogin(acc.role)}
                    className="justify-start border-[#e2e8f0] text-xs text-[#0d2b45] hover:bg-[#eef3f7]"
                  >
                    {acc.label}
                  </Button>
                ))}
                <Link
                  to="/c/demo-token"
                  className="inline-flex h-8 items-center justify-start rounded-md border border-[#e2e8f0] bg-white px-3 text-xs font-medium text-[#1e5a6e] hover:bg-[#eef3f7]"
                >
                  Candidat (/c)
                </Link>
              </div>
            </div>
          )}
        </div>

        <div className="mx-auto flex w-full max-w-[420px] items-center justify-between pt-6 text-xs text-[#5b6b7a]">
          <span>Doxa · Plateforme de recrutement</span>
          <div className="flex items-center gap-3">
            {DEMO_MODE && (
              <button
                type="button"
                onClick={() => setDemoOpen((o) => !o)}
                className="inline-flex items-center gap-1 font-medium text-[#1e5a6e] hover:underline"
              >
                Accès démo
                <ChevronDown
                  className={`h-3 w-3 transition-transform ${demoOpen ? "rotate-180" : ""}`}
                />
              </button>
            )}
            <span className="font-medium text-[#0d2b45]">Besoin d&apos;aide ?</span>
          </div>
        </div>
      </main>
    </div>
  );
}
