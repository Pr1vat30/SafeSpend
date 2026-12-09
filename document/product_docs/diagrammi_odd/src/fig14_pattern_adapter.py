"""Figura 14 - Pattern Adapter (GeminiAdapter)."""
import sys
from um import *

s = SVG(920, 560, "fig14-adapter", "Pattern Adapter – GeminiAdapter",
        "AssistantService usa solo le interfacce LanguageModel e ChatSession; GeminiAdapter e "
        "GeminiChatSession le realizzano traducendo le chiamate verso la libreria google-genai.")
cl = U(s, 40, 40, 250, "«service»", "AssistantService", [],
       ["+ process_message(user,", "    message, history)"], role="client")
lm = U(s, 340, 40, 260, "«interface»", "LanguageModel", [], ["+ start_chat(system, tools)"],
       italic=True, role="target")
cs = U(s, 640, 40, 240, "«interface»", "ChatSession", [], ["+ send(text)", "+ send_result(results)"],
       italic=True, role="target")
ga = U(s, 340, 210, 260, "«adapter»", "GeminiAdapter", ["- client: genai.Client"], ["+ start_chat(system, tools)"],
       kind="focal", role="adapter")
gs = U(s, 640, 210, 240, "«adapter»", "GeminiChatSession", ["- chat: genai Chat"],
       ["+ send(text)", "+ send_result(results)"], kind="focal", role="adapter")
yb = max(ga.bottom, gs.bottom) + 56
gg = U(s, 340, yb, 540, "«libreria esterna»", "google-genai", [],
       ["Client.chats.create(model, config) · chat.send_message(parts)"], kind="external", role="adaptee")
s.edge([(cl.right, 92), (lm.x, 92)])
s.edge([(lm.right, 92), (cs.x, 92)])
s.label((lm.right + cs.x) / 2, 84, "crea")
s.edge([(ga.cx, ga.y), (ga.cx, lm.bottom)], color=INK, dash="5,4", head="tri", sw=1.1)
s.edge([(gs.cx, gs.y), (gs.cx, cs.bottom)], color=INK, dash="5,4", head="tri", sw=1.1)
s.edge([(ga.cx, ga.bottom), (ga.cx, gg.y)])
s.edge([(gs.cx, gs.bottom), (gs.cx, gg.y)])
note(s, 40, 230, ["Sostituire il modello richiede", "solo un nuovo adapter", "(RNF_IN_1); nei test", "LanguageModel è realizzata", "da un modello finto."])
y = gg.bottom + 40
s.legend(y, [("dep", "dipendenza «use»", None), ("realize", "realizzazione", None),
             ("box", "libreria esterna", (EXT_FILL, EXT_STROKE))])
s.h = int(y + 44)
s.save(sys.argv[1])
