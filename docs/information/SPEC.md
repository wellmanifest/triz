<!-- metafile: {"id": "triz-spec", "kind": "information", "version": "0.1.0", "updated": "2026-12-13", "owner": "wellmanifest/triz", "authority": "ADVISORY"} -->

# Specyfikacja normatywna `wellmanifest/triz` (`0.1.0`)

## 1. Zakres i cel

Pakiet `wellmanifest/triz` formalizuje przejście **Mostem TRIZ** (Teoria Rozwiązywania Innowacyjnych Zadań, G. Altshuller) jako walidowany maszynowo kontrakt danych (`wellmanifest.triz/case/v1` oraz `wellmanifest.triz/pilot-catalog/v1`), aby zespoły i agenty LLM rozwiązywały sprzeczności systemowe bez metody prób i błędów oraz bez obchodzenia bramek bezpieczeństwa.

## 2. Pięć kroków Mostu TRIZ

1. **Problem konkretny** (`specific_problem`): opis rzeczywistego defektu/ograniczenia w danym repozytorium lub urządzeniu, wraz z zasobami systemowymi (`resources`) i **Idealnym Wynikiem Końcowym** (`ifr` — *Ideal Final Result*).
2. **Uogólnienie do sprzeczności** (`contradiction`):
   - **Sprzeczność techniczna**: wskazanie pary parametrów `1..39` (`improving_parameter != worsening_parameter`) z `data/parameters_39.json`.
   - **Sprzeczność fizyczna**: jawna opozycja (`physical_opposition`) tego samego elementu (np. „szybki bez backupu w dev” vs „zweryfikowany z dowodem odzysku w prod”) rozwiązana jednym z 4 wymiarów rozdzielenia (`in_time`, `in_space`, `upon_condition`, `between_whole_and_parts`).
3. **Odczyt Macierzy Sprzeczności** (`matrix_lookup`): pobranie z `data/contradiction_matrix.json` listy zasad `1..40` w **oryginalnej kolejności statystyki patentowej** (najczęstsze w patentach jako pierwsze).
4. **Ocena wszystkich wskazanych zasad** (`principle_evaluations`): każda zasada zwrócona przez macierz musi otrzymać jawny werdykt `applied | adapted | rejected` wraz z uzasadnieniem (`rationale`). Zabrania się cichego pomijania zasad niewygodnych.
5. **Konkretne rozwiązanie i dowód** (`selected_solution`, `verification`): mapowanie zastosowanych zasad na konkretne pliki/artefakty oraz odtwarzalne komendy lub metryki weryfikacji.

## 3. Reguły walidacji (fail-closed)

| Kod | Reguła | Warunek odrzucenia |
| --- | --- | --- |
| `TRIZ-SCHEMA-001` | Schemat i identyfikatory | Brak wymaganych pól, błędny `schema`, `id` spoza `^triz-[a-z0-9-]+$` lub zły `domain`/`status`. |
| `TRIZ-AUTH-001` | Granica uprawnień | `authority != "ADVISORY"` lub `verification.grants_authority != false`. Analiza TRIZ nigdy nie zastępuje `ifuri-validator-agent[bot]`, `TellMesh` ani `change_lease_check.py`. |
| `TRIZ-BRIDGE-001` | Poprawność sprzeczności | Parametry spoza `1..39`, `improving == worsening`, albo `contradiction.type in {"physical", "hybrid"}` bez `physical_separation`. |
| `TRIZ-MATRIX-001` | Wierność macierzy | Dla pary `(improving, worsening)` obecnej w `data/contradiction_matrix.json` pole `matrix_lookup.principles` różni się treścią lub kolejnością patentową. |
| `TRIZ-RATIONALE-001` | Kompletność oceny zasad | Pominięto choć jedną zasadę wskazaną przez `matrix_lookup.principles`, zduplikowano zasadę albo wskazano w `applied_principles` zasadę oznaczoną jako `rejected`. |
| `TRIZ-IFR-001` | Idealny Wynik Końcowy i zasoby | Puste `ifr` lub brak listy lokalnych zasobów `resources`. |
| `TRIZ-VERIFY-001` | Weryfikowalność rozwiązania | Brak podsumowania rozwiązania lub brak zarówno komend weryfikacyjnych, jak i mierzalnych metryk. |

## 4. Kontrakty plików

- `data/parameters_39.json` (`wellmanifest.triz/parameters/v1`) — 39 kanonicznych parametrów inżynierskich z mapowaniem na hardware (`maskservice/*`) oraz systemy autonomiczne.
- `data/principles_40.json` (`wellmanifest.triz/principles/v1`) — 40 kanonicznych zasad wynalazczych.
- `data/contradiction_matrix.json` (`wellmanifest.triz/matrix/v1`) — zweryfikowany podzbiór macierzy w kolejności częstości patentowej + 4 reguły rozdzielenia fizycznego.
- `schemas/triz-case.schema.json`, `schemas/triz-catalog.schema.json`, `schemas/triz-matrix.schema.json` — schematy JSON Schema Draft 2020-12.
- `src/triz_standard.py` — silnik referencyjny i CLI bez zewnętrznych bibliotek.
