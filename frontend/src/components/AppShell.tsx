import { useState, type ReactNode } from "react";
import {
  Bell,
  Bot,
  Briefcase,
  Calendar,
  ClipboardCheck,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  X,
} from "lucide-react";
import { NavLink, useNavigate } from "react-router-dom";
import type { Role } from "@/api/enums";
import { useAuth } from "@/auth/AuthContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { AiAssistantDrawer } from "@/features/ai-assistant";
import { useNotifications } from "@/hooks/useNotifications";
import { cn } from "@/lib/utils";
import { ROLE_LABELS } from "./StatusBadge";

interface NavItem {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
}

const NAV_BY_ROLE: Record<Exclude<Role, "CANDIDATE">, NavItem[]> = {
  MANAGER: [
    { to: "/manager", label: "Mes demandes", icon: LayoutDashboard },
  ],
  DRH: [
    { to: "/drh", label: "Pilotage DRH", icon: ShieldCheck },
  ],
  RECRUITER: [
    { to: "/recruiter", label: "Portefeuille offres", icon: Briefcase },
  ],
  INTERNAL_EVALUATOR: [
    { to: "/coordinator", label: "Planning entretiens", icon: Calendar },
  ],
  OPERATIONAL_EVALUATOR: [
    { to: "/evaluator", label: "Mes évaluations", icon: ClipboardCheck },
  ],
};

interface AppShellProps {
  title: string;
  children: ReactNode;
  onOpenAi?: () => void;
}

export function AppShell({ title, children, onOpenAi }: AppShellProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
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

  function handleLogout() {
    logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Sidebar desktop */}
      <aside className="hidden w-64 shrink-0 flex-col border-r bg-white md:flex">
        <div className="flex h-14 items-center gap-2.5 border-b px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-sm font-bold text-white">
            D
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold">Doxa Recrutement</p>
            <p className="truncate text-[11px] text-slate-500">TC XIII</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-slate-900 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
                  )
                }
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t p-3 text-xs text-slate-500">
          <div className="flex items-center gap-2 px-2 py-1.5">
            <FileText className="h-3.5 w-3.5 text-slate-400" />
            <span className="truncate">{user.full_name}</span>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleLogout}
            className="mt-1 w-full justify-start gap-2 text-slate-600 hover:text-red-600"
          >
            <LogOut className="h-4 w-4" />
            Déconnexion
          </Button>
        </div>
      </aside>

      {/* Mobile sidebar drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileNavOpen(false)}
          />
          <aside className="relative z-50 flex w-64 flex-col bg-white p-4">
            <div className="mb-4 flex items-center justify-between">
              <span className="font-semibold">Doxa Recrutement</span>
              <button type="button" onClick={() => setMobileNavOpen(false)}>
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileNavOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium",
                        isActive ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100",
                      )
                    }
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </NavLink>
                );
              })}
            </nav>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleLogout}
              className="gap-2"
            >
              <LogOut className="h-4 w-4" />
              Déconnexion
            </Button>
          </aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b bg-white px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 md:hidden"
              aria-label="Menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="truncate text-base font-semibold text-slate-900">{title}</h1>
            <Badge variant="secondary" className="hidden sm:inline-flex">
              {ROLE_LABELS[user.role]}
            </Badge>
          </div>

          <div className="flex items-center gap-2">
            {/* Notifications bell */}
            <div className="relative">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setNotifOpen((o) => !o)}
                className="relative"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="ml-1 rounded-full bg-red-600 px-1.5 text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </Button>

              {notifOpen && (
                <div className="absolute right-0 z-30 mt-2 w-80 rounded-xl border bg-white p-3 shadow-lg">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-700">Notifications</span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-xs text-slate-400 hover:text-slate-600"
                    >
                      Fermer
                    </button>
                  </div>
                  {notifications.length === 0 ? (
                    <p className="py-4 text-center text-xs text-slate-500">
                      Aucune notification.
                    </p>
                  ) : (
                    <ul className="max-h-72 space-y-2 overflow-y-auto">
                      {notifications.map((n) => (
                        <li
                          key={n.id}
                          onClick={() => !n.is_read && markRead(n.id)}
                          className={cn(
                            "cursor-pointer rounded-lg border p-2.5 text-xs transition-colors",
                            n.is_read
                              ? "border-slate-100 bg-white text-slate-500"
                              : "border-blue-100 bg-blue-50/60 text-slate-900",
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
              className="gap-1.5"
            >
              <Bot className="h-4 w-4" />
              <span className="hidden sm:inline">Assistant IA</span>
            </Button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>

      <AiAssistantDrawer open={aiOpen} onClose={() => setAiOpen(false)} role={user.role} />
    </div>
  );
}
