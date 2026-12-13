<!-- metafile: {"id": "triz-adoption", "kind": "information", "version": "0.1.0", "updated": "2026-12-13", "owner": "wellmanifest/triz", "authority": "ADVISORY"} -->

# Przewodnik wdrożenia `wellmanifest/triz` w projektach

## 1. Kiedy sięgać po Most TRIZ (zamiast kolejnej poprawki „na siłę”)

Uruchom analizę TRIZ zawsze wtedy, gdy:
1. **Circuit breaker UriBus lub CoTutorial otwiera się po >= 2 nieudanych próbach** — powtarzanie tej samej klasy naprawy oznacza nierozwiązaną sprzeczność techniczną lub fizyczną.
2. **Optymalizacja psuje niezawodność lub bezpieczeństwo** — np. przyspieszenie UI (`stacknet`) psuje magistralę I2C/SPI2, włączenie twardego CSP (`tellmesh-com`) blokuje skrypty strony, a skrócenie kroku CoTutorial do `<30 s` wymaga równoległości z zachowaniem jednostkowych paragonów CAS.
3. **Brak zgody co do obejścia polityki** — np. `make flash` bez backupu w dev vs pełny dowód odzysku w produkcji (`wellmanifest/deployment`), albo dryf kwalifikacji po commitach governance (`maskservice/domains`).

## 2. Praktyczna procedura 5 minut

### Krok 1: Nazwij IFR i sprzeczność
Zamiast „jak zrobić szybszą pętlę?”, zapytaj:
- **Co chcę poprawić?** → znajdź parametr w `list-parameters` (np. `#9 Prędkość`, `#28 Dokładność pomiaru`, `#39 Produktywność`).
- **Co się przy tym psuje?** → znajdź parametr pogarszany (np. `#27 Niezawodność`, `#25 Strata czasu`, `#36 Złożoność`).
- **Czy ten sam obiekt musi mieć cechy przeciwstawne?** → opisz sprzeczność fizyczną i wybierz rozdzielenie (`in_time`, `in_space`, `upon_condition`, `between_whole_and_parts`).

### Krok 2: Odpytaj silnik CLI

```bash
PYTHONPATH=/home/tom/github/wellmanifest/triz/src python3 -m triz_standard \
  lookup --improve 39 --worsen 27

PYTHONPATH=/home/tom/github/wellmanifest/triz/src python3 -m triz_standard \
  separate --dimension upon_condition
```

### Krok 3: Oceń wszystkie wskazane zasady (nie pomijaj żadnej)
Zapisz przypadek jako JSON (`wellmanifest.triz/case/v1`) w repozytorium lub w tickecie, oceń każdą zasadę z macierzy (`applied` / `adapted` / `rejected`) i zwaliduj:

```bash
PYTHONPATH=/home/tom/github/wellmanifest/triz/src python3 -m triz_standard \
  validate-case <sciezka/do/triz-case.json>
```

## 3. Integracja z mechanizmami ekosystemu

| Mechanizm | Jak łączy się z TRIZ |
| --- | --- |
| **`Planfile` (`PLF-*`) / `new-ticket.sh`** | W `intent.json` / opisie ticketa wpisz identyfikator pary `(improving:worsening)` i wybrane zasady zamiast ogólnego „fix bug”. |
| **`wellmanifest/nolimits`** | `nolimits` gasi natychmiastowy limit operacyjny (`ENOSPC`, `timeout`, `quarantine`); TRIZ projektuje docelową poprawkę usuwającą źródłową sprzeczność. |
| **`CoTutorial + TellMesh`** | Jeśli rozwiązanie TRIZ wymaga zmiany konfiguracji chronionej lub uprawnień operatora (np. aktualizacja `domains-qualification/profile.json`, masowe wygaszenie lease'ów), wynikowa akcja przechodzi przez `ops_cotutorial.py` + paragon `tmrcpt1.`. |
| **`maskservice/*` (C2004 / StackNet / DisplayNet / Fleet / Domains)** | Zastosowania na sprzęcie mapują się bezpośrednio na 4 wymiary fizyczne (czas cyklu ADC/LVGL, magistrala I2C/SPI vs HMI, tryb kalibracji vs praca ciągła, dev vs prod flash). |
