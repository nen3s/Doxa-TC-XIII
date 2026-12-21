import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";
import { DEMO_MODE } from "@/api/client";
import type { Role } from "@/api/enums";
import { DEMO_ACCOUNTS } from "@/api/mocks";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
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
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <Card className="w-full max-w-md shadow-sm">
        <CardHeader className="space-y-1 text-center">
          <div className="mx-auto mb-2 flex h-11 w-11 items-center justify-center rounded-xl bg-slate-900 text-lg font-bold text-white">
            D
          </div>
          <CardTitle className="text-2xl font-semibold">Doxa Recrutement</CardTitle>
          <CardDescription>
            Connectez-vous à votre espace interne sécurisé
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-5">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="email">Adresse e-mail</Label>
              <Input
                id="email"
                type="email"
                placeholder="prenom.nom@doxa.dz"
                autoComplete="email"
                {...register("email")}
              />
              {errors.email && (
                <p className="text-xs text-red-600">{errors.email.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="password">Mot de passe</Label>
              <Input
                id="password"
                type="password"
                placeholder="••••••••"
                autoComplete="current-password"
                {...register("password")}
              />
              {errors.password && (
                <p className="text-xs text-red-600">{errors.password.message}</p>
              )}
            </div>

            {serverError && (
              <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                {serverError}
              </div>
            )}

            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? "Connexion..." : "Se connecter"}
            </Button>
          </form>

          {DEMO_MODE && (
            <>
              <Separator />
              <div className="space-y-2.5">
                <p className="text-center text-xs font-medium text-slate-500">
                  Accès rapide démo (sans backend requis)
                </p>
                <div className="grid grid-cols-2 gap-2">
                  {DEMO_ACCOUNTS.map((acc) => (
                    <Button
                      key={acc.role}
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => handleDemoLogin(acc.role)}
                      className="justify-start text-xs"
                    >
                      {acc.label}
                    </Button>
                  ))}
                  <Link
                    to="/c/demo-token"
                    className="inline-flex h-8 items-center justify-start rounded-md border border-input bg-background px-3 text-xs font-medium text-slate-700 hover:bg-accent hover:text-accent-foreground"
                  >
                    Candidat (lien magique)
                  </Link>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
