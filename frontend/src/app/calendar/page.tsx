import { CalendarView } from "@/components/calendar/CalendarView";
import { Screen } from "@/components/frame/Screen";

export default function CalendarPage() {
  return (
    <Screen
      eyebrow="Pianificazione finanziaria"
      title="Calendario"
      subtitle="Voci ricorrenti, movimenti pianificati e accantonamenti dei giorni dell'orizzonte di proiezione. Seleziona un giorno per vedere importi, categorie e saldo previsto a fine giornata."
    >
      <CalendarView />
    </Screen>
  );
}
