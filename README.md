# ChęćAPPka - System zapisów na zadania podczas ćwiczeń

**ChęćAPPka** to aplikacja webowa stworzona w celu usprawnienia organizacji zajęć ćwiczeniowych, w szczególności z matematyki, i wyeliminowania chaosu towarzyszącego zgłaszaniu się studentów do rozwiązywania zadań przy tablicy.

System automatyzuje proces tworzenia list zapisowych bezpośrednio z plików PDF z listami zadań oraz pilnuje limitów i terminów zgłoszeń w czasie rzeczywistym.

> **Wersja hostowana (PythonAnywhere):** 
    http://hissszpanka.eu.pythonanywhere.com  
> **Autor** 
    Jakub Nowak (295578)



## 1. Opis problemu i założenia projektu

Na tradycyjnych zajęciach ćwiczeniowych zapisywanie się studentów do tablicy odbywa się ustnie w trakcie zajęć lub na komunikatorach przed nimi, co zabiera czas dydaktyczny, powoduje nieporozumienia co do kolejności zgłoszeń i utrudnia równomierny podział przykładów.

**ChęćAPPka rozwiązuje ten problem poprzez:**
* automatyczne wyodrębnienie zadań i ich podpunktów z pliku PDF dostarczonego przez prowadzącego,
* udostępnienie studentom przejrzystej, interaktywnej siatki zapisowej przed zajęciami,
* egzekwowanie limitu maksymalnie **2 przykładów na studenta** w ramach jednych zajęć,
* automatyczne i nieodwracalne zamknięcie zapisów dokładnie w chwili rozpoczęcia zajęć.



## 2. Wymagania funkcjonalne i niefunkcjonalne

### Wymagania funkcjonalne
* **Rejestracja i uwierzytelnianie użytkowników:**
  * Rejestracja konta studenckiego przy użyciu 6-cyfrowego numeru indeksu, imienia i nazwiska oraz hasła.
  * Logowanie z podziałem na role: **Student** oraz **Administrator (Prowadzący)**.
* **Panel Studenta (`/`)**:
  * Przegląd zaplanowanych oraz archiwalnych terminów zajęć wraz ze statusem zapisów (`Otwarte` / `Zamknięte`).
  * Podgląd treści wszystkich zadań i podpunktów z informacją, które przykłady są wolne, zajęte przez innych studentów (wyświetlane imię i nazwisko) lub wybrane przez zalogowanego użytkownika.
  * Zapisywanie się na wolne przykłady, wypisywanie się oraz swobodne przepisywanie między przykładami w trakcie trwania zapisów (limit: **2 przykłady** na jedne zajęcia).
  * Licznik czasu rzeczywistego odliczający do zamknięcia zapisów i automatycznie odświeżający widok po upływie terminu.
* **Panel Administratora (`/admin`)**:
  * Tworzenie nowych zajęć z określeniem nazwy, daty i godziny rozpoczęcia (moment zamknięcia zapisów) oraz zakończenia.
  * Import listy zadań bezpośrednio z pliku `.pdf` (obsługa parsera AI opartego o model Gemini lub lokalnego parsera opartego o wyrażenia regularne).
  * Podgląd tabeli zbiorczej z przypisanymi studentami (imię, nazwisko, numer indeksu) dla wybranych zajęć.
  * Usuwanie zajęć wraz z powiązanymi zadaniami i zapisami.

### Wymagania niefunkcjonalne
* **Bezpieczeństwo danych:** 
    Hasła użytkowników są hashowane przed zapisem do bazy danych (`werkzeug.security`), a sesje użytkowników są chronione kluczem aplikacji.
* **Spójność współbieżnych zapisów:** 
    Ochrona przed sytuacją, gdy dwóch studentów kliknie ten sam wolny przykład w tej samej chwili.
* **Responsywność:** 
    Interfejs dopasowuje się zarówno do ekranów komputerów, jak i urządzeń mobilnych.



## 3. Stos technologiczny i struktura projektu

* **Backend:** Python 3.10+, Flask 3.1.3
* **Baza danych:** SQLite 3
* **Frontend:** HTML5, CSS3, JavaScript (jQuery 4.1.0)
* **Przetwarzanie PDF:** `google-genai` + `pydantic` (tryb AI) oraz `pypdf` + `re` (tryb offline)

ChecAPPka /<br />
├── init.py                 # Automatyczny konfigurator środowiska <br />
├── app.py                  # Główna logika aplikacji, routing, obsługa sesji i zapisów /<br />
├── init_db.py              # Inicjalizacja bazy SQLite i utworzenie domyślnego konta admina /<br />
├── schema.sql              # Definicja tabel bazy danych /<br />
├── ai_parser.py            # Parser PDF wykorzystujący Gemini API i schematy Pydantic /<br />
├── pdf_parser.py           # Klasyczny parser PDF oparty o pypdf i wyrażenia regularne /<br />
├── requirements.txt        # Lista wymaganych bibliotek Pythona /<br />
├── database.db             # Plik bazy danych SQLite /<br />
├── templates/ /<br />
│    ├── login.html          # Widok logowania i rejestracji /<br />
│    ├── dashboard.html      # Panel studenta z siatką przykładów /<br />
│    └── admin.html          # Panel administratora do zarządzania zajęciami /<br />
├── static/ /<br />
│    ├── login.css / .js     # Style i przełączanie zakładek logowania/rejestracji /<br />
│    ├── dashboard.css / .js # Style kafelków zadań i licznik czasu /<br />
│    ├── admin.css / .js     # Style panelu admina, walidacja formularza i licznik /<br />
│    ├── jquery-4.1.0.min.js # Biblioteka jQuery /<br />
│    └── favicon.png         # Ikona aplikacji /<br />
└── przykladowe_listy/      # Przykładowe pliki PDF z zadaniami z algebry



## 4. Struktury danych, baza danych i logika parsowania

### Relacyjna baza danych
* Aplikacja wykorzystuje trzy powiązane tabele w bazie SQLite:
    1. **`users`** – przechowuje konta użytkowników (`id`, `username` jako unikalny numer indeksu lub `admin`, `password_hash`, `full_name`, `role` z ograniczeniem `CHECK IN ('student', 'admin')`).
    2. **`classes`** – przechowuje terminy zajęć (`id`, `name`, `start_time`, `end_time` w formacie `YYYY-MM-DD HH:MM`).
    3. **`tasks`** – przechowuje wyodrębnione podpunkty (`id`, `class_id`, `task_number`, `task_description`, `example_label`, `example_content`, `student_id`). Zastosowano klucze obce z kaskadowym usuwaniem (`ON DELETE CASCADE` przy usunięciu zajęć) oraz czyszczeniem przypisania (`ON DELETE SET NULL`).

### Struktury danych w pamięci i przetwarzanie PDF
* **Grupowanie zadań (`group_tasks_by_number()`)**: Płaska lista wierszy z bazy SQLite jest transformowana w słownik zagnieżdżony, w którym kluczem jest numer zadania (np. `'2.1'`), a wartością słownik zawierający treść polecenia (`description`) oraz uporządkowaną listę obiektów przykładów (`examples`).
* **Dwa tryby parsowania PDF**:
  1. **Parser AI (`AI = True`, `ai_parser.py`)** – przesyła plik PDF do modelu Gemini 3.5 Lite lub 4 Hydrogen z wymuszeniem ustrukturyzowanego wyjścia (`TaskList` / `TaskItem` w bibliotece **Pydantic**). Konwertuje złożone wzory matematyczne na czysty zapis Unicode i pomija sekcje z odpowiedziami.
  2. **Parser klasyczny offline (`AI = False`, `pdf_parser.py`)** – wykorzystuje bibliotekę `pypdf` oraz wyrażenia regularne (`re`). Zawiera własny algorytm podziału linii (`split_line_into_examples`) śledzący głębokość nawiasów `paren_depth`, dzięki czemu nie rozcina wyrażeń matematycznych zawierających litery wewnątrz nawiasów (np. `f(a)`), oraz mapuje potęgi na indeksy górne Unicode.
    > **Uwaga dotycząca parsera offline:** 
    * Zwykły parser oparty na wyrażeniach regularnych ma swoje ograniczenia wynikające z różnorodności kodowania znaków w plikach PDF. Najlepiej działa na dołączonych do projektu oficjalnych listach zadań z algebry. Dla niestandardowych dokumentów PDF zalecany jest tryb `AI = True`.



## 5. Walidacja danych i obsługa sytuacji błędnych

Aplikacja weryfikuje dane zarówno po stronie klienta (HTML5 i JavaScript), jak i po stronie serwera (Flask i SQLite):

* **Rejestracja i logowanie:**
  * Walidacja formatu numeru indeksu oraz imienia i nazwiska.
  * Weryfikacja identyczności hasła i jego powtórzenia przed utworzeniem konta.
  * Obsługa próby ponownej rejestracji na ten sam numer indeksu.
* **Tworzenie zajęć i import PDF:**
  * Podwójna walidacja przedziału czasowego – blokada utworzenia zajęć, jeśli godzina zakończenia jest wcześniejsza lub równa godzinie rozpoczęcia.
  * Weryfikacja rozszerzenia przesyłanego pliku.
  * Obsługa błędów odczytu pliku z komunikatem.
* **Zapisy na zadania i współbieżność:**
  * Blokada zapisów po upływie `start_time`.
  * Weryfikacja limitu ilości zapisów na przykłady po stronie serwera.
  * Obsługa próby zapisania się na ten sam przykład przez dwóch studentów.


## 6. Instrukcja uruchomienia lokalnego

### Wymagania wstępne:
* Zainstalowany **Python 3.10+** wraz z menedżerem pakietów `pip`

### Krok po kroku:

1. **Przejdź do głównego katalogu projektu** w terminalu (CMD / PowerShell / Terminal):
  cd sciezka/do/folderu/ChecAPPka
  * wypakuj plik .zip
  

2. **Utwórz i aktywuj wirtualne środowisko (`venv`)**:
   * **Windows:**
    python -m venv .venv
    .venv\Scripts\activate

   * **Linux / macOS:**
    python3 -m venv .venv
    source .venv/bin/activate

  *Po poprawnej aktywacji na początku linii w terminalu pojawi się przedrostek `(.venv)`.*

3. **Zainstaluj wymagane biblioteki z pliku `requirements.txt`**:
  pip install -r requirements.txt

4. **Skonfiguruj tryb odczytu plików PDF**:
  * **Tryb AI:**
    Utwórz w głównym katalogu projektu plik `.env` i umieść w nim swój klucz Google Gemini API GEMINI_API_KEY=twoj_klucz_api_gemini

  * **Tryb Offline:**
    Dostępny jest bez uprzedniej konfiguracji poprzez włącznenie odpowiedniego trybu w panelu administratora.

5. **Uruchom aplikację**:
  python app.py

  * Przy pierwszym uruchomieniu program automatycznie utworzy plik bazy danych oraz skonfiguruje domyślne konto administratora.

6. **Otwórz aplikację w przeglądarce**:
  * **Adres lokalny:** `http://127.0.0.1:5050`
  * **Domyślne dane administratora:**
    * **Login:** `admin`
    * **Hasło:** `admin123`
