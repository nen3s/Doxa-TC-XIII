import { useState, type ReactNode } from "react";
import {
  Bell,
  Briefcase,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  Grid,
  LayoutGrid,
  LogOut,
  Menu,
  PlusCircle,
  Search,
  ShieldCheck,
  Sparkles,
  UserCheck,
  X,
} from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import type { Role } from "@/api/enums";
import { useAuth } from "@/auth/AuthContext";
import { Button } from "@/components/ui/button";
import { AiAssistantDrawer } from "@/features/ai-assistant";
import { useNotifications } from "@/hooks/useNotifications";
import { cn } from "@/lib/utils";
import { DoxaLogo, TopographicLines } from "./DoxaBrand";
import { ROLE_LABELS } from "./StatusBadge";

export interface ShellNavItem {
  key: string;
  label: string;
  icon: typeof LayoutGrid;
}

const NAV_BY_ROLE: Record<Exclude<Role, "CANDIDATE">, ShellNavItem[]> = {
  MANAGER: [
    { key: "dashboard", label: "Mes demandes", icon: LayoutGrid },
    { key: "form", label: "Exprimer un besoin", icon: PlusCircle },
    { key: "validation", label: "Validation finale", icon: CheckCircle2 },
  ],
  DRH: [
    { key: "dashboard", label: "Tableau de bord", icon: LayoutGrid },
    { key: "requests", label: "Examen des demandes", icon: FileText },
    { key: "strategies", label: "Validation stratégies", icon: CheckCircle2 },
    { key: "decisions", label: "Centre de décision", icon: ShieldCheck },
    { key: "audit", label: "Journal d'audit", icon: Search },
  ],
  RECRUITER: [
    { key: "portfolio", label: "Portefeuille d'offres", icon: Briefcase },
    { key: "detail", label: "Fiche & Stratégie", icon: FileText },
    { key: "screening", label: "Présélection & RAG", icon: Search },
    { key: "synthesis", label: "Synthèse DRH", icon: ClipboardCheck },
  ],
  INTERNAL_EVALUATOR: [
    { key: "calendar", label: "Calendrier entretiens", icon: Calendar },
    { key: "matrix", label: "Matrice compétences", icon: Grid },
    { key: "complements", label: "Compléments demandés", icon: FileText },
  ],
  OPERATIONAL_EVALUATOR: [
    { key: "agenda", label: "Mes entretiens", icon: Calendar },
    { key: "dossier", label: "Dossier d'évaluation", icon: ClipboardCheck },
  ],
};

interface AppShellProps {
  title: string;
  breadcrumbSection?: string;
  activeNavKey?: string;
  onNavSelect?: (key: string) => void;
  children: ReactNode;
  onOpenAi?: () => void;
  /** Offre affichée à l'écran : l'assistant s'y réfère si l'utilisateur n'en nomme pas. */
  offerId?: string;
}

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/);
  if (parts.length >= 2) return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  return name.slice(0, 2).toUpperCase();
}

export function AppShell({
  title,
  breadcrumbSection,
  activeNavKey,
  onNavSelect,
  children,
  onOpenAi,
  offerId,
}: AppShellProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const { notifications, unreadCount, markRead } = useNotifications(
    Boolean(user && user.role !== "CANDIDATE"),
  );

  if (!user || user.role === "CANDIDATE") {
    return <>{children}</>;
  }

  const navItems = NAV_BY_ROLE[user.role] ?? [];
  const currentKey = activeNavKey ?? navItems[0]?.key;
  const currentNavLabel = navItems.find((i) => i.key === currentKey)?.label ?? title;
  const spaceName = breadcrumbSection ?? title;

  function handleLogout() {
    logout();
    navigate("/login", { replace: true });
  }

  function handleNavClick(key: string) {
    if (onNavSelect) {
      onNavSelect(key);
    } else {
      navigate(`${location.pathname}?tab=${key}`);
    }
    setMobileNavOpen(false);
  }

  const sidebarContent = (
    <div className="relative flex h-full flex-col justify-between overflow-hidden bg-[#0d2b45] text-white">
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          backgroundImage:
            "radial-gradient(circle at 100% 100%, rgba(30, 90, 110, 0.45) 0%, rgba(30, 90, 110, 0) 65%)",
        }}
      />
      <TopographicLines className="absolute right-0 bottom-16 left-0 h-28 w-full opacity-60" />

      <div className="relative z-10 flex flex-1 flex-col">
        {/* Brand header */}
        <div className="border-b border-white/10 px-6 py-5">
          <DoxaLogo showInternalBadge />
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1 p-4">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = item.key === currentKey;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => handleNavClick(item.key)}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-lg px-3.5 py-2.5 text-left text-sm font-medium transition-colors",
                  active
                    ? "bg-[#1e5a6e] text-white shadow-xs"
                    : "text-white/85 hover:bg-white/10 hover:text-white",
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Footer user card */}
      <div className="relative z-10 border-t border-white/10 p-4">
        <div className="flex items-center justify-between gap-2 px-1 py-1">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#6ba7a0] text-xs font-semibold text-[#0d2b45]">
              {getInitials(user.full_name)}
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-medium text-white">{user.full_name}</p>
              <p className="truncate text-[11px] text-[#b7d4e6]/80">
                {user.department ?? ROLE_LABELS[user.role]}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Déconnexion"
            className="rounded-md p-1.5 text-[#b7d4e6]/80 hover:bg-white/10 hover:text-white"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
        <p className="mt-2 px-1 text-[10px] tracking-widest text-[#b7d4e6]/60 uppercase">
          — DOXA / PILOTAGE
        </p>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#f7f9fb] text-[#0d2b45]">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-dashed border-[#b7d4e6]/25 md:block">
        {sidebarContent}
      </aside>

      {/* Mobile sidebar */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div className="fixed inset-0 bg-black/45" onClick={() => setMobileNavOpen(false)} />
          <aside className="relative z-50 w-64">
            <button
              type="button"
              onClick={() => setMobileNavOpen(false)}
              className="absolute top-4 right-3 z-20 rounded-md p-1 text-white/80 hover:text-white"
              aria-label="Fermer le menu"
            >
              <X className="h-5 w-5" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-[#e2e8f0] bg-white px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="rounded-md p-1.5 text-[#5b6b7a] hover:bg-[#eef3f7] md:hidden"
              aria-label="Menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 truncate text-xs sm:text-sm">
              <span className="text-[#5b6b7a]">{spaceName}</span>
              <span className="text-[#94a3b8]">&gt;</span>
              <span className="truncate font-semibold text-[#0d2b45]">{currentNavLabel}</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="hidden items-center gap-1.5 rounded-full border border-[#e2e8f0] bg-[#f7f9fb] px-3 py-1 text-xs font-medium text-[#0d2b45] sm:inline-flex">
              <UserCheck className="h-3.5 w-3.5 text-[#1e5a6e]" />
              {ROLE_LABELS[user.role]}
            </div>

            {/* Notifications */}
            <div className="relative">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setNotifOpen((o) => !o)}
                className="relative border-[#e2e8f0] bg-white text-[#0d2b45]"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-amber-500 px-1 text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </Button>

              {notifOpen && (
                <div className="absolute right-0 z-30 mt-2 w-80 rounded-2xl border border-[#e2e8f0] bg-white p-3 shadow-lg">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#0d2b45]">Notifications</span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-xs text-[#5b6b7a] hover:text-[#0d2b45]"
                    >
                      Fermer
                    </button>
                  </div>
                  {notifications.length === 0 ? (
                    <p className="py-4 text-center text-xs text-[#5b6b7a]">
                      Aucune notification.
                    </p>
                  ) : (
                    <ul className="max-h-72 space-y-2 overflow-y-auto">
                      {notifications.map((n) => (
                        <li
                          key={n.id}
                          onClick={() => !n.is_read && markRead(n.id)}
                          className={cn(
                            "cursor-pointer rounded-xl border p-2.5 text-xs transition-colors",
                            n.is_read
                              ? "border-[#e2e8f0] bg-white text-[#5b6b7a]"
                              : "border-[#1e5a6e]/25 bg-[#eef3f7] text-[#0d2b45]",
                          )}
                        >
                          <p className="font-semibold">{n.title}</p>
                          <p className="mt-0.5 text-[11px]">{n.body}</p>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>

            <Button
              type="button"
              size="sm"
              onClick={() => (onOpenAi ? onOpenAi() : setAiOpen(true))}
              className="gap-1.5 rounded-lg bg-[#1e5a6e] text-white hover:bg-[#164656]"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Assistant IA</span>
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>

      <AiAssistantDrawer
        open={aiOpen}
        onClose={() => setAiOpen(false)}
        role={user.role}
        offerId={offerId}
      />
    </div>
  );
}
