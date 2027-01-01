# Punkty schronienia – województwo śląskie

Interaktywna mapa punktów schronienia (miejsc ochronnych) w woj. śląskim
z podziałem na województwo, powiaty i gminy, ze statystykami
(punkty na 10 tys. mieszkańców, ranking JST) i historią zmian tydzień do tygodnia.

Zakładka **Statystyki** pokazuje wykresy w czasie dla województwa, powiatu lub gminy: liczbę punktów i strukturę dostępności, zmiany między odczytami, punkty na 10 tys. mieszkańców oraz gminy z największym przyrostem i spadkiem.

Zakładka **Raporty** tworzy raport do druku dla województwa, powiatu lub gminy: podsumowanie w kilku zdaniach, najważniejsze liczby, mapę obszaru, wykresy w czasie, strukturę dostępności na tle wyższych jednostek, odniesienia statystyczne (miejsca w rankingach, średnie i mediany, gminy tego samego typu) i tabelę danych. Okres: cała historia, ostatni miesiąc, ostatni kwartał lub wybrane odczyty od–do. Przyciski: „Drukuj / zapisz PDF” (układ A4) i „Eksport do Excela” (plik .xlsx). Bezpośredni link: `#raporty`.

W tej samej zakładce jest **raport błędów i braków** (przełącznik „Błędy i braki”, link `#bledy`): lista punktów do sprawdzenia dla województwa, powiatu lub gminy z rodzajem problemu, opisem, tym, co sprawdzić, datą pierwszego wykrycia i pustą kolumną „Uwagi gminy”. Wykrywane są: współrzędne poza województwem, brak adresu lub numeru, adres w mieście bez ulicy, gmina w źródle niezgodna ze współrzędnymi (błędy); punkty o tych samych współrzędnych, powtórzone adresy, przesunięcie o ponad 500 m (do weryfikacji); gminy bez punktów (braki). Punkty, które zniknęły z kolejnego pliku dane.gov.pl, są pokazywane osobno jako „punkty usunięte” (ostatnie 90 dni) – informacyjnie, bez potwierdzania i bez liczenia ich jako problem. Raport pokazuje też, ile problemów doszło i ile poprawiono od poprzedniego odczytu.

**Oznaczanie jako prawidłowe.** Pozycje raportu – błędy, „do weryfikacji” i „gmina bez punktów” – które okazały się poprawne (np. kilka klatek pod jednym adresem, skrzyżowanie poza miejscowością bez adresu, punkt tuż przy granicy gmin), zaznacza się w raporcie błędów, wpisuje uwagę i klika „Oznacz jako prawidłowe”. Otwiera się gotowe zgłoszenie (issue) na GitHubie; po kliknięciu „Create” automat (`.github/workflows/weryfikacja.yml`, `scripts/weryfikacja.py`) dopisuje wpis do `data/zweryfikowane.json`, przelicza raport, zamyka zgłoszenie i publikuje stronę. Działa tylko dla zgłoszeń właściciela repozytorium. Wpis przestaje obowiązywać, gdy pod adresem lub w miejscu pojawi się nowy punkt albo któryś punkt zmieni adres lub położenie; zatwierdzony błąd punktu – gdy zmieni się jego adres, opis błędu (np. gmina w źródle) albo położenie o ponad 50 m. Po zatwierdzeniu „niezgodnej gminy” punkt liczy się we wszystkich statystykach do gminy podanej w źródle (od bieżącego odczytu; wcześniejsze odczyty się nie zmieniają), a po cofnięciu znowu do gminy ze współrzędnych. Gdy źródło podaje „Nieznana”, zostaje gmina ze współrzędnych. Cofnięcie: przycisk „Cofnij” w sekcji „Zweryfikowane jako prawidłowe”.

Zakładka **Porównanie** (link `#porownanie`) zestawia województwo śląskie (albo inne wybrane województwo) z pozostałymi 15 na danych dla całej Polski: kartogram i ranking dla 7 wskaźników (punkty na 10 tys. mieszkańców, na 100 km², wynik względem trendu gęstości zaludnienia, udział punktów całodobowych, zmiana w okresie, odsetek gmin bez punktów, mediana powiatów), wykres rozrzutu „gęstość zaludnienia a punkty na mieszkańca” z linią trendu, strukturę dostępności, rozkład w powiatach (współczynnik Giniego ważony ludnością i odsetek mieszkańców w powiatach poniżej połowy średniej krajowej), typy gmin (miejskie, miejsko-wiejskie, wiejskie), dynamikę od pierwszego odczytu, miejsca w rankingach i komentarz słowny. Przy każdym wykresie jest przycisk „Pobierz PNG” (przy kartach z kilkoma wykresami: wszystkie razem albo pojedynczo); obraz ma zawsze białe tło, tytuł, datę, legendę i źródło. Ten sam materiał jako raport do druku, Worda i Excela jest w zakładce Raporty pod przełącznikiem „Porównanie województw”.

Każdy raport można też zapisać jako plik Word (przycisk „Eksport do Worda”), żeby przed wydrukiem coś usunąć albo dopisać komentarz.

Zakładka **Informacje** (link `#informacje`) pokazuje opracowanie „Punkty schronienia – wyciąg z przepisów i analiza” (stan prawny na 16.12.2026): przepisy ustawy o ochronie ludności i obronie cywilnej z komentarzem, porównanie z OZO i miejscami schronienia, identyfikację, oznakowanie, obowiązki, Program OLiOC 2027–2031, harmonogram i wnioski, z grafikami i spisem treści. Grafiki są w katalogu `informacje/`.

Zakładka **Zasięgi** (link `#zasiegi`) pokazuje obszar, do którego w 5 minut samego marszu dochodzi się od punktu schronienia po drogach, chodnikach i ścieżkach, dla osób sprawnych (1,4 m/s), dzieci (1,1 m/s) i seniorów (0,9 m/s). Zasięg to pas 12 m z każdej strony osi drogi przycięty do obrysów budynków, liczony od ściany budynku z punktem najbliższej drogi; może wychodzić poza gminę, powiat i województwo. Kartogram udziału budynków mieszkalnych (BDOT10k) w zasięgu (budynek liczy się w gminie, na której terenie leży, i jest w zasięgu także wtedy, gdy sięga do niego tylko punkt z sąsiedniej gminy) z podziałem na województwo, powiaty albo gminy i lista „Zakres” z wszystkimi jednostkami, jak w Raportach; jednostka wybrana w Zasięgach jest wybrana też w Mapie, Statystykach i Raportach, i odwrotnie. Kliknięcie jednostki działa jak na Mapie: okienko z danymi i od razu karta po prawej, dwuklik dodatkowo przybliża; przycisk pod +/− pokazuje całe województwo, a mapy nie da się wysunąć poza nie. Po przybliżeniu pasy zasięgów; po kliknięciu punktu zasięgi trzech grup. Filtr dostępności punktów. W widoku gminy przycisk „Pokaż propozycje nowych punktów” pokazuje do 10 budynków publicznych (szkoły, przedszkola, urzędy, straż pożarna, przychodnie, szpitale, ośrodki pomocy społecznej, hale sportowe, domy kultury, biblioteki), które najbardziej zwiększyłyby liczbę budynków mieszkalnych w zasięgu seniorów, dla każdej gminy; ta sama lista jest w raporcie gminy i w eksporcie do Excela. Propozycje można odrzucić z uzasadnieniem (zaznaczenie, „Odrzuć zaznaczone”) i cofnąć odrzucenie: przycisk otwiera zgłoszenie na GitHubie, automat „Rejestr propozycji punktów” (`.github/workflows/propozycje-rejestr.yml`) zapisuje je w `data/propozycje_odrzucone.json` i przelicza propozycje tej gminy. Gdy w budynku z propozycji pojawi się punkt w danych z dane.gov.pl, propozycja przechodzi na stałe do listy „Zaakceptowane”. Zasięgi przelicza w całości automat „Zasięgi 5 minut” raz w tygodniu, we wtorek po aktualizacji punktów (`.github/workflows/zasiegi.yml`, około 1,5 godziny); zmiany w skryptach przeliczają tylko propozycje całego województwa (około godziny), a zmiana w rejestrze odrzuceń tylko propozycje danej gminy; dane (około 290 MB) są w wydaniu `zasiegi-dane` na GitHubie, a nie w historii repozytorium.

**Podkład mapy i PNG.** W prawym górnym rogu map w zakładkach Mapa i Zasięgi jest wybór podkładu: bez podkładu, OpenStreetMap, jasny szary (odbarwiony OpenStreetMap) albo ortofotomapa z Geoportalu (GUGiK). Wybór jest wspólny dla obu map i zapamiętywany w przeglądarce (`podklad.js`). Przycisk „Pobierz PNG” zapisuje mapę w podwójnej rozdzielczości, z tytułem, datą, legendą i źródłami, zawsze na jasnym tle: w Mapie widoczny fragment mapy (z przybliżeniem), w Zasięgach jednostkę wybraną w „Zakres” (albo zasięg klikniętego punktu). Jeśli serwer podkładu nie pozwala skopiować obrazu, PNG powstaje bez podkładu i mówi o tym stopka.

Aplikacja wymaga internetu: dane, biblioteki mapy i wykresów, czcionki i podkład są pobierane przy otwarciu strony.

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
| `data/pl/stan.json` | cała Polska, bieżący odczyt: punkty w województwach i powiatach wg dostępności, w gminach (liczba) |
| `data/pl/historia.json` | cała Polska, jeden wpis na odczyt: województwa wg dostępności i powiaty (od 7.09.2026, odtworzone z archiwalnych plików) |
| `data/pl/historia_gminy.json` | archiwum: liczba punktów w każdej gminie Polski w każdym odczycie |
| `data/pl/ludnosc.json` | ludność gmin i powiatów całej Polski z Banku Danych Lokalnych GUS (aktualizowana raz w roku) |
| `data/pl/teryt.json` | rejestr TERYT GUS (województwa, powiaty, gminy z rodzajem) i powierzchnia województw |
| `data/pl/granice_woj.json` | uproszczone granice województw do kartogramu |
| `scripts/polska.py` | zestawienie dla całej Polski (wywoływane przez `update_data.py`) |
| `scripts/ludnosc_gus.py` | pobranie ludności gmin z API BDL GUS |
| `.github/workflows/ludnosc.yml` | automat „Ludność gmin z GUS”: 1 lipca i na żądanie |
| `scripts/update_data.py` | skrypt aktualizacji (tylko standardowy Python, bez dodatkowych pakietów) |
| `scripts/rebuild_history.sh` | odtworzenie całej historii od zera z archiwalnych plików CSV |
| `.github/workflows/update-data.yml` | automatyczna aktualizacja w każdy wtorek |
| `.github/workflows/deploy.yml` | publikacja strony na GitHub Pages |
| `zasiegi.js` | zakładka Zasięgi |
| `podklad.js` | wybór podkładu map (Mapa, Zasięgi) i zapis mapy do PNG |
| `zasiegi/index.html` | przekierowanie ze strony pilotażu do zakładki |
| `.github/workflows/zasiegi.yml` | automat „Zasięgi 5 minut”: pełne przeliczenie zasięgów tylko we wtorek o 10:00 (albo ręcznie, tryb „pelne”); po zmianie skryptów lub listy odrzuconych i ręcznie domyślnie tylko propozycje na zasięgach z ostatniego wydania (kilka minut); publikuje `zasiegi-data.zip` w wydaniu `zasiegi-dane` |
| `zasiegi/data/` (tylko na stronie, z wydania) | `meta.json` (parametry, liczby budynków mieszkalnych w zasięgu wg maski dostępności), `pokrycie_<TERYT>.json` (scalone zasięgi gminy wg prędkości i dostępności), `obiekty_<TERYT>.json` (zasięgi pojedynczych budynków z punktami) |
| `scripts/zasiegi/propozycje.py` | propozycje nowych punktów (pilotaż: Gliwice, Knurów, Cieszyn, Bobrowniki): do 10 budynków publicznych z BDOT10k na gminę, które obejmą najwięcej budynków mieszkalnych w 5-minutowym zasięgu seniorów; pomija budynki z punktem, bliżej niż 200 m po drogach od punktu i odrzucone |
| `data/propozycje_odrzucone.json` | budynki odrzucone z propozycji (id BDOT10k, gmina, uwaga, data) |
| `scripts/zasiegi/licz_zasiegi.py` | przeliczenie zasięgów: `python3 scripts/zasiegi/licz_zasiegi.py` (całe województwo) albo z kodami TERYT gmin; potrzebuje `pip install shapely pyproj pyarrow pyshp numpy`, pobiera sieć z Overture Maps (S3) i budynki BDOT10k z opendata.geoportal.gov.pl |

Dostępność w `points.json`: `0` = na żądanie, `1` = całodobowa, `2` = określone godziny.

## Źródła danych

- Punkty: „Punkty schronienia — dane CSV”, Komenda Główna PSP,
  [dane.gov.pl, zbiór 28058](https://dane.gov.pl/pl/dataset/28058),
  plik `https://gdziesieukryc.pl/PS_XML/punkty_schronienia.csv` (cała Polska, aktualizowany co tydzień).
- Granice JST: Państwowy Rejestr Granic, GUGiK.
- Ludność: GUS (przez Eurostat/GISCO LAU 2024), stan na 1.01.2024 r.
- Podkład mapy: © współtwórcy OpenStreetMap.

Gmina punktu jest wyznaczana ze współrzędnych (punkt w wielokącie gminy), a nie z pola
„Gmina” w CSV, bo część rekordów ma tam „Nieznana” lub gminę sąsiednią. Wyjątek: punkty z zatwierdzoną „niezgodną gminą” w raporcie błędów.
Punkty, których współrzędne wypadają poza województwem, są pomijane (ich liczba jest w `points.json`).

## Jak działa cotygodniowa aktualizacja

W każdy wtorek o 7:00 czasu polskiego GitHub uruchamia `update-data.yml`, który:

1. pobiera CSV z punktami dla całej Polski,
2. wybiera woj. śląskie i przypisuje punkty do gmin,
3. porównuje z poprzednim tygodniem i dopisuje wpis do `data/history.json` oraz plik do `data/changes/`,
4. przelicza `data/stats.json`,
5. commituje zmiany do `main` i publikuje stronę na nowo,
6. zapisuje oryginalny plik CSV w archiwum (niżej).

**Archiwum CSV.** Oryginalny plik z każdego odczytu, dla całej Polski i bez żadnych zmian, jest w wydaniu
[`archiwum-csv`](https://github.com/Michal-Kon/PS/releases/tag/archiwum-csv) jako `punkty_schronienia_RRRR-MM-DD.zip`
(od pierwszego odczytu w 2027 r.; wcześniejszych oryginałów nie ma). Nie jest w katalogu `data/`, bo pliki szybko
powiększałyby repozytorium i stronę. Ponowne uruchomienie tego samego dnia zastępuje plik. Plik, którego skrypt nie
zdołał przeliczyć, ma w nazwie dopisek `_nieprzeliczony`. Paczkę można podać wprost do skryptu:
`python3 scripts/update_data.py --date RRRR-MM-DD --csv punkty_schronienia_RRRR-MM-DD.zip`.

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

## Porównanie województw – skąd są dane

- Punkty dla całej Polski pochodzą z tego samego cotygodniowego pliku CSV. Poza woj. śląskim gmina punktu jest ustalana na podstawie pól „Powiat” i „Gmina” z pliku (rekordy „Nieznana” w miastach na prawach powiatu trafiają do miasta); w śląskim – ze współrzędnych, jak na mapie. Liczba punktów w województwie jest liczona według pola „Województwo”.
- Ludność: GUS, Bank Danych Lokalnych, zmienna 72305 (ludność ogółem, stan na 31 grudnia). Automat „Ludność gmin z GUS” pobiera ją 1 lipca każdego roku; można go też uruchomić ręcznie (Actions → „Ludność gmin z GUS” → Run workflow).
- Typ gminy (miejska, wiejska, miejsko-wiejska) – rejestr TERYT GUS w `data/pl/teryt.json` (stan na 1.01.2026). Po zmianach w podziale administracyjnym (zwykle 1 stycznia) plik warto odświeżyć; gminy, które zmieniły tylko rodzaj, są dopasowywane automatycznie.
- Trend gęstości: regresja logarytmu liczby punktów na 10 tys. mieszkańców względem logarytmu gęstości zaludnienia (16 województw). „Ponad trend” to różnica między wynikiem a wartością z trendu w procentach.
