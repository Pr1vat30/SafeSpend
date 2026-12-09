/**
 * Sections of the side menu. Each module adds ONE line here when its page exists (like
 * `router.py` in the backend), in the order of the SDD subsystems.
 */

export interface NavItem {
  href: string;
  label: string;
}

export const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/transactions", label: "Transazioni" },
  { href: "/categories", label: "Categorie" },
  { href: "/reconciliation", label: "Riconciliazione" },
  { href: "/recurring-rules", label: "Voci ricorrenti" },
  { href: "/planned-transactions", label: "Movimenti pianificati" },
  { href: "/alerts", label: "Alert" },
  { href: "/calendar", label: "Calendario" },
  { href: "/simulation", label: "Simulazione" },
  { href: "/goals", label: "Obiettivi" },
  { href: "/achievements", label: "Achievements" },
  { href: "/assistant", label: "Assistente" },
  { href: "/profile", label: "Profilo" },
];
