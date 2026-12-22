import { LayoutDashboard } from "lucide-react";
import { AppShell, EmptyState, PageHeader, type NavItem } from "@/components";

const BASE_NAV: NavItem[] = [{ to: ".", label: "Tableau de bord", icon: LayoutDashboard, end: true }];

export function SpacePlaceholder({
  spaceLabel,
  title,
  description,
  branchName,
  navItems,
}: {
  spaceLabel: string;
  title: string;
  description: string;
  branchName: string;
  navItems?: NavItem[];
}) {
  return (
    <AppShell spaceLabel={spaceLabel} currentLabel="Aperçu" navItems={navItems ?? BASE_NAV}>
      <PageHeader eyebrow={spaceLabel} title={title} subtitle={description} />
      <EmptyState
        title={`Espace prêt — branche ${branchName}`}
        description="Le socle partagé (Auth, RBAC, Design System Figma, notifications 15s, API alignée) est opérationnel. Les écrans détaillés arrivent dans la branche dédiée."
      />
    </AppShell>
  );
}
