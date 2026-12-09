import { AssistantChat } from "@/components/assistant/AssistantChat";
import { Screen } from "@/components/frame/Screen";

export default function AssistantPage() {
  return (
    <Screen
      eyebrow="Assistente AI"
      title="Assistente conversazionale"
      subtitle="Fai domande su saldo, Safe-to-Spend, scadenze e sostenibilità di una spesa. Ogni valore numerico è calcolato da SafeSpend e mostrato in un riquadro separato dal testo."
    >
      <AssistantChat />
    </Screen>
  );
}
