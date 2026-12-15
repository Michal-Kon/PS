# Punkty schronienia – województwo śląskie

Interaktywna mapa punktów schronienia (miejsc ochronnych) w woj. śląskim
z podziałem na województwo, powiaty i gminy, ze statystykami
(punkty na 10 tys. mieszkańców, ranking JST) i historią zmian tydzień do tygodnia.

Zakładka **Statystyki** pokazuje wykresy w czasie dla województwa, powiatu lub gminy: liczbę punktów i strukturę dostępności, zmiany między odczytami, punkty na 10 tys. mieszkańców oraz gminy z największym przyrostem i spadkiem.

Zakładka **Raporty** tworzy raport do druku dla województwa, powiatu lub gminy: podsumowanie w kilku zdaniach, najważniejsze liczby, mapę obszaru, wykresy w czasie, strukturę dostępności na tle wyższych jednostek, odniesienia statystyczne (miejsca w rankingach, średnie i mediany, gminy tego samego typu) i tabelę danych. Okres: cała historia, ostatni miesiąc, ostatni kwartał lub wybrane odczyty od–do. Przyciski: „Drukuj / zapisz PDF” (układ A4) i „Eksport do Excela” (plik .xlsx). Bezpośredni link: `#raporty`.

W tej samej zakładce jest **raport błędów i braków** (przełącznik „Błędy i braki”, link `#bledy`): lista punktów do sprawdzenia dla województwa, powiatu lub gminy z rodzajem problemu, opisem, tym, co sprawdzić, datą pierwszego wykrycia i pustą kolumną „Uwagi gminy”. Wykrywane są: współrzędne poza województwem, brak adresu lub numeru, adres w mieście bez ulicy, gmina w źródle niezgodna ze współrzędnymi (błędy); punkty o tych samych współrzędnych, powtórzone adresy, przesunięcie o ponad 500 m (do weryfikacji); punkty usunięte w ostatnich 90 dniach i gminy bez punktów (braki). Raport pokazuje też, ile problemów doszło i ile poprawiono od poprzedniego odczytu.

**Oznaczanie jako prawidłowe.** Pozycje „do weryfikacji” i „gmina bez punktów”, które okazały się poprawne (np. kilka klatek pod jednym adresem), zaznacza się w raporcie błędów, wpisuje uwagę i klika „Oznacz jako prawidłowe”. Otwiera się gotowe zgłoszenie (issue) na GitHubie; po kliknięciu „Create” automat (`.github/workflows/weryfikacja.yml`, `scripts/weryfikacja.py`) dopisuje wpis do `data/zweryfikowane.json`, przelicza raport, zamyka zgłoszenie i publikuje stronę. Działa tylko dla zgłoszeń właściciela repozytorium. Wpis przestaje obowiązywać, gdy pod adresem lub w miejscu pojawi się nowy punkt albo któryś punkt zmieni adres lub położenie. Cofnięcie: przycisk „Cofnij” w sekcji „Zweryfikowane jako prawidłowe”.

Każdy raport można też zapisać jako plik Word (przycisk „Eksport do Worda”), żeby przed wydrukiem coś usunąć albo dopisać komentarz.

Strona: https://michal-kon.github.io/PS/ (po włączeniu GitHub Pages, patrz niżej)

## Co jest w repozytorium

| Ścieżka | Zawartość |
|---|---|
| `index.html` | cała aplikacja (Leaflet + podkład OpenStreetMap), bez kroku budowania |
| `data/points.json` | punkty w woj. śląskim: `[szer., dług., dostępność, TERYT gminy, adres, identyfikator]` |
| `data/gminy.json`, `powiaty.json`, `woj.json` | granice (PRG GUGiK, uproszczone) + ludność gmin (GUS 1.01.2024) |
| `data/stats.json` | liczba punktów, podział wg dostępności i punkty na 10 tys. mieszk. dla każdej JST |
| `data/history.json` | jeden wpis na każdy odczyt (od 7.09.2026): suma, struktura dostępności, nowe / usunięte / zmienione (także w podziale na rodzaj zmiany), dla każdej gminy liczba punktów wg dostępności (`gminy`) i zmiany `[nowe, usunięte, zmienione]` (`gch`) |
| `data/changes/RRRR-MM-DD.json` | szczegółowa lista zmian z danego tygodnia (które punkty doszły, zniknęły, zmieniły adres, położenie lub dostępność) |
| `data/bledy.json` | raport błędów i braków: bieżące problemy z datą pierwszego wykrycia i historia ich liczby (tworzony przez skrypt aktualizacji) |
| `data/zweryfikowane.json` | pozycje raportu błędów oznaczone jako prawidłowe (numer, rodzaj, punkty, data, uwaga, numer zgłoszenia) |
| `scripts/update_data.py` | skrypt aktualizacji (tylko standardowy Python, bez dodatkowych pakietów) |
| `scripts/rebuild_history.sh` | odtworzenie całej historii od zera z archiwalnych plików CSV |
| `.github/workflows/update-data.yml` | automatyczna aktualizacja w każdy wtorek |
| `.github/workflows/deploy.yml` | publikacja strony na GitHub Pages |

Dostępność w `points.json`: `0` = na żądanie, `1` = całodobowa, `2` = określone godziny.

## Źródła danych

- Punkty: „Punkty schronienia — dane CSV”, Komenda Główna PSP,
  [dane.gov.pl, zbiór 28058](https://dane.gov.pl/pl/dataset/28058),
  plik `https://gdziesieukryc.pl/PS_XML/punkty_schronienia.csv` (cała Polska, aktualizowany co tydzień).
- Granice JST: Państwowy Rejestr Granic, GUGiK.
- Ludność: GUS (przez Eurostat/GISCO LAU 2024), stan na 1.01.2024 r.
- Podkład mapy: © współtwórcy OpenStreetMap.

Gmina punktu jest wyznaczana ze współrzędnych (punkt w wielokącie gminy), a nie z pola
„Gmina” w CSV, bo część rekordów ma tam „Nieznana” lub gminę sąsiednią.
Punkty, których współrzędne wypadają poza województwem, są pomijane (ich liczba jest w `points.json`).

## Jak działa cotygodniowa aktualizacja

W każdy wtorek o 7:00 czasu polskiego GitHub uruchamia `update-data.yml`, który:

1. pobiera CSV z punktami dla całej Polski,
2. wybiera woj. śląskie i przypisuje punkty do gmin,
3. porównuje z poprzednim tygodniem i dopisuje wpis do `data/history.json` oraz plik do `data/changes/`,
4. przelicza `data/stats.json`,
5. commituje zmiany do `main` i publikuje stronę na nowo.

Jeśli w nowym pliku jest o ponad połowę mniej punktów niż poprzednio, skrypt przerywa pracę
bez zapisu (ochrona przed uszkodzonym plikiem źródłowym). Nieudane uruchomienie widać
w zakładce **Actions**, a GitHub wysyła o nim e-mail.

Aktualizację można też uruchomić ręcznie: **Actions → Cotygodniowa aktualizacja danych → Run workflow**.

## Pierwsze uruchomienie (jednorazowo, w ustawieniach repozytorium)

1. **GitHub Pages:** Settings → Pages → *Build and deployment* → *Source*: wybierz **GitHub Actions**.
2. **Actions:** w publicznym repozytorium są włączone domyślnie. Jeśli nie, Settings → Actions → General →
   *Allow all actions and reusable workflows*.
3. Po zmianie źródła Pages wejdź w **Actions → Publikacja strony → Run workflow**, żeby opublikować stronę od razu.

## Uruchomienie lokalnie

```bash
python3 scripts/update_data.py            # pobiera świeże dane
python3 scripts/update_data.py --csv punkty_schronienia.csv   # z pliku
python3 -m http.server 8000               # potem otwórz http://localhost:8000
```

Strony nie da się otworzyć bezpośrednio z dysku (`file://`), bo przeglądarka blokuje wtedy wczytywanie plików JSON.
