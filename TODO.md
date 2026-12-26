# TODO

Tasks from the Scope Ecosystem r6.1 register. The live status is in the local Planfile;
each ticket carries the identifier given here.

## at-02: Uczestnik spotkania i kreator link+opcjonalny kod; najpierw spec i badania.

- [ ] Acceptance: LiveKit/WebRTC własny room, jawny agent, osobne zgody audio/screen/storage, połączenie z LLM, URG brak możliwości; inne platformy tylko z oficjalnym wspieranym adapterem, no-fit lub human-gate; nie zapisuj kodów w logu.
- Priority: P1
- Depends on: none
- Contract: done (`schemas/atlas-agent-session.schema.json`, session v2). Open: the same rules shown with a real
  participant in a live room, which is task `aa-02` of `prototypowanie/atlas-agent`.

## atag-01: Przygotuj Docker Compose: własny serwer WebRTC, widoczny uczestnik Atlas Agent, fixture LLM i UI Atlas, mocno ograniczony network.

- [ ] Acceptance: uczestnik dołącza do izolowanego test-room poprzez URL i opcjonalny kod; oczekuje w lobby, nie omija MFA; publikuje syntetyczny obraz oraz tekst; po zakończeniu zgody zatrzymuje przechwytywanie. Restart wznawia stan, duplikat nie tworzy dwóch agentów. Brak adaptera skutkuje no-fit/URG; nie wysyła kodów ani tokenów do LLM.
- Priority: P1
- Depends on: none

## atag-02: Zbuduj kreator i macierz adapterów komunikatorów oraz modelu LLM.

- [ ] Acceptance: weryfikowane hosty, link/kod, zgody, rola, lobby/MFA, funkcje publikacji i subskrypcji, status join i leak-free logs; tylko oficjalnie wspierane adaptery. Testy pozytywne i negatywne, brak obsługi daje lukę URG, nie obietnicę logowania.
- Priority: P2
- Depends on: none
