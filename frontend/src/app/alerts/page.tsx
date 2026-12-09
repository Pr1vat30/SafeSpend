import { AlertsPanel } from "@/components/planning/AlertsPanel";
import { Screen } from "@/components/planning/ui";


export default function AlertsPage() {
  return (
    <Screen
      eyebrow="Controllo del rischio"
      title="Alert"
      subtitle="Avvisi creati ogni giorno e dopo ogni modifica dei dati. Si chiudono da soli quando la condizione non è più vera."
    >
      <AlertsPanel />
    </Screen>
  );
}
