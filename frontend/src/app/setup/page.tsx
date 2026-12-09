import type { Metadata } from "next";

import { SetupForm } from "@/components/profile/SetupForm";

export const metadata: Metadata = { title: "Configurazione iniziale" };

export default function SetupPage() {
  return <SetupForm />;
}
