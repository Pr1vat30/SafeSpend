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
  { href: "/simulation", label: "Simulazione" },
  { href: "/profile", label: "Profilo" },
];
