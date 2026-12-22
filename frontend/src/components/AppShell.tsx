import { useState, type ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Bell,
  ChevronRight,
  LogOut,
  Menu,
  Sparkles,
  UserCheck,
  X,
  type LucideIcon,
} from "lucide-react";
import { DEMO_MODE } from "@/api/client";
import { ROLE_LABELS, ROLE_SHORT_LABELS, type Role } from "@/api/enums";
import { getRoleHome, useAuth } from "@/auth";
import { useNotifications } from "@/hooks";
import { useAiDrawer } from "@/features/ai-assistant/AiDrawerContext";
import { cn } from "@/lib/utils";
import { DoxaMark, TopoPattern } from "./DoxaLogo";
import { formatDateTimeFr } from "./LayoutBits";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
  badge?: number;
}

const DEMO_ROLES: Array<Exclude<Role, "CANDIDATE">> = [
  "MANAGER",
  "DRH",
  "RECRUITER",
  "INTERNAL_EVALUATOR",
  "OPERATIONAL_EVALUATOR",
];

function initials(name: string) {
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");
}

export function AppShell({
  spaceLabel,
  currentLabel,
  navItems,
  children,
}: {
  spaceLabel: string;
  currentLabel: string;
  navItems: NavItem[];
  children: ReactNode;
}) {
  const { user, logout, switchDemoRole } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const { items: notifications, unreadCount, markRead } = useNotifications(Boolean(user));
  const { toggle: toggleAi } = useAiDrawer();

  if (!user) return null;

  const sidebarContent = (
    <div className="doxa-sidebar-bg relative flex h-full w-[256px] flex-col overflow-hidden border-r border-dashed border-[#b7d4e6]/25 text-white">
      <TopoPattern className="absolute bottom-14 left-0 h-40 w-full opacity-25" />

      <div className="relative z-10 flex items-center justify-between border-b border-white/10 px-6 py-6">
        <div className="flex items-center gap-2.5">
          <DoxaMark />
          <span className="text-base font-semibold lowercase tracking-[-0.4px]">doxa</span>
        </div>
        <span className="rounded-full border border-white/15 bg-white/10 px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.5px] text-[#b7d4e6]">
          interne
        </span>
      </div>

      <nav className="relative z-10 flex flex-1 flex-col gap-1 p-4">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center justify-between gap-2 rounded-lg px-3.5 py-2.5 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-[#1e5a6e] text-white shadow-xs"
                    : "text-white/80 hover:bg-white/10 hover:text-white"
                )
              }
            >
              <span className="flex items-center gap-2.5">
                <Icon className="size-4 shrink-0" />
                {item.label}
              </span>
              {typeof item.badge === "number" && item.badge > 0 && (
                <span className="rounded-full bg-[#f59e0b] px-1.5 py-0.5 text-[10px] font-bold text-[#0d2b45]">
                  {item.badge}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="relative z-10 border-t border-white/10 p-4">
        {DEMO_MODE && (
          <div className="mb-3 rounded-xl border border-white/10 bg-white/5 p-2.5">
            <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.8px] text-[#b7d4e6]">
              Changer de rôle (démo)
            </p>
            <select
              aria-label="Changer de rôle démo"
              value={user.role}
              onChange={(e) => {
                const role = e.target.value as Exclude<Role, "CANDIDATE">;
                switchDemoRole(role);
                navigate(getRoleHome(role));
              }}
              className="w-full rounded-lg border border-white/15 bg-[#0d2b45] px-2 py-1.5 text-xs text-white outline-none focus:border-[#6ba7a0]"
            >
              {DEMO_ROLES.map((r) => (
                <option key={r} value={r}>
                  {ROLE_SHORT_LABELS[r]}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="flex items-center justify-between gap-2 px-1 py-1">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-[#6ba7a0] text-xs font-semibold text-[#0d2b45]">
              {initials(user.full_name)}
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-white">{user.full_name}</p>
              <p className="truncate text-xs text-[#b7d4e6]">{user.title ?? ROLE_SHORT_LABELS[user.role]}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate("/login");
            }}
            className="rounded-lg p-1.5 text-[#b7d4e6] hover:bg-white/10 hover:text-white"
            title="Se déconnecter"
            aria-label="Se déconnecter"
          >
            <LogOut className="size-4" />
          </button>
        </div>

        <div className="mt-2.5 flex items-center gap-1.5 px-1">
          <span className="h-px w-4 bg-[#b7d4e6]/50" />
          <span className="text-[10px] uppercase tracking-[1px] text-[#b7d4e6]/70">
            Doxa / Pilotage
          </span>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#f7f9fb]">
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile drawer sidebar */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-[#0d2b45]/50" onClick={() => setSidebarOpen(false)} />
          <div className="relative z-10 h-full">
            {sidebarContent}
            <button
              type="button"
              onClick={() => setSidebarOpen(false)}
              className="absolute right-2 top-2 rounded-lg bg-white/10 p-1.5 text-white"
              aria-label="Fermer le menu"
            >
              <X className="size-4" />
            </button>
          </div>
        </div>
      )}

      {/* Main content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-[#e2e8f0]/80 bg-white/95 px-4 py-3.5 backdrop-blur-sm sm:px-6">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg p-1.5 text-[#0d2b45] hover:bg-slate-100 lg:hidden"
              aria-label="Ouvrir le menu"
            >
              <Menu className="size-5" />
            </button>
            <nav className="flex min-w-0 items-center gap-1.5 text-xs font-medium" aria-label="Fil d'Ariane">
              <span className="truncate text-[#5b6b7a]">{spaceLabel}</span>
              <ChevronRight className="size-3.5 shrink-0 text-[#94a3b8]" />
              <span className="truncate text-[#0d2b45]">{currentLabel}</span>
            </nav>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            <span className="hidden items-center gap-1.5 rounded-full bg-[#b7d4e6]/40 px-2.5 py-1 text-xs font-medium text-[#0d2b45] sm:inline-flex">
              <UserCheck className="size-3.5 text-[#1e5a6e]" />
              {ROLE_LABELS[user.role]}
            </span>

            {/* Notifications popover */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((o) => !o)}
                className="relative flex size-9 items-center justify-center rounded-lg text-[#0d2b45] hover:bg-slate-100"
                aria-label={`Notifications (${unreadCount} non lues)`}
              >
                <Bell className="size-[18px]" />
                {unreadCount > 0 && (
                  <span className="absolute right-1.5 top-1.5 flex size-2.5 rounded-full bg-[#f59e0b] ring-2 ring-white" />
                )}
              </button>
              {notifOpen && (
                <>
                  <div className="fixed inset-0 z-10" onClick={() => setNotifOpen(false)} />
                  <div className="animate-doxa-in absolute right-0 z-20 mt-2 w-80 overflow-hidden rounded-2xl border border-[#e2e8f0] bg-white shadow-xl">
                    <div className="flex items-center justify-between border-b border-[#e2e8f0] px-4 py-3">
                      <span className="text-sm font-semibold text-[#0d2b45]">Notifications</span>
                      <span className="rounded-full bg-[#e6f0f5] px-2 py-0.5 text-[11px] font-medium text-[#1e5a6e]">
                        {unreadCount} non lue(s)
                      </span>
                    </div>
                    <div className="max-h-80 divide-y divide-slate-100 overflow-y-auto">
                      {notifications.length === 0 ? (
                        <p className="p-4 text-center text-xs text-[#5b6b7a]">Aucune notification.</p>
                      ) : (
                        notifications.slice(0, 8).map((n) => (
                          <button
                            key={n.id}
                            type="button"
                            onClick={() => markRead(n.id)}
                            className={cn(
                              "flex w-full flex-col gap-0.5 px-4 py-3 text-left transition-colors hover:bg-slate-50",
                              !n.is_read && "bg-[#f7f9fb]"
                            )}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-xs font-semibold text-[#0d2b45]">{n.title}</span>
                              {!n.is_read && <span className="size-2 shrink-0 rounded-full bg-[#f59e0b]" />}
                            </div>
                            <p className="text-xs leading-relaxed text-[#5b6b7a]">{n.body}</p>
                            <span className="text-[10px] text-slate-400">{formatDateTimeFr(n.created_at)}</span>
                          </button>
                        ))
                      )}
                    </div>
                  </div>
                </>
              )}
            </div>

            {/* AI Assistant button (internal roles only — Candidate never renders AppShell) */}
            <button
              type="button"
              onClick={toggleAi}
              className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-[#1e5a6e] px-3.5 text-sm font-medium text-white shadow-xs transition-colors hover:bg-[#17495a]"
            >
              <Sparkles className="size-4" />
              <span className="hidden sm:inline">Assistant IA</span>
            </button>
          </div>
        </header>

        <main className="mx-auto flex w-full max-w-[1280px] flex-1 flex-col gap-6 p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
