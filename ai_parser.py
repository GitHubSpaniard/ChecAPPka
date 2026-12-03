from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

load_dotenv()


MODEL = "gemini-4-hydrogen"


class TaskItem(BaseModel):
    task_number: str
    task_description: str
    example_label: str
    example_content: str


class TaskList(BaseModel):
    tasks: list[TaskItem]


PROMPT = r"""
Wyodrębnij wszystkie zadania oraz ich podpunkty z załączonego pliku PDF.

ZASADY STRUKTURY:
1. Zwróć każdy podpunkt jako osobny element listy, zachowując dokładną kolejność z dokumentu.
2. task_number: numer zadania (np. "2.1", "1", "3.5") – identyczny dla wszystkich podpunktów tego samego zadania.
3. task_description: ogólna treść/polecenie zadania (np. "Oblicz granice ciągów:").
4. example_label: oznaczenie podpunktu (np. "a)", "b)", "1)"). Jeśli zadanie nie ma podpunktów, wpisz "—" i zostaw example_content puste ("").
5. example_content: treść konkretnego podpunktu, bez powtarzania oznaczenia "a)" na początku i bez zbędnych przecinków lub średników na końcu wyliczenia.
6. Pomiń nagłówki dokumentu, stopki, numery stron oraz sekcje "ODPOWIEDZI", "WSKAZÓWKI", "ROZWIĄZANIA".
7. NIE rozwiązuj zadań, nie upraszczaj wyrażeń i nie zmieniaj treści – przepisz dokładnie oryginalne dane.

ZASADY FORMATOWANIA MATEMATYKI (CZYSTY UNICODE, ZERO LATEXA):
- ZAKAZ LaTeXa: nigdy nie używaj znaków $, $$, \frac, \sqrt, \int, \left, \right itp. Każde wyrażenie ma być gotowe do wyświetlenia jako zwykły tekst HTML.
- Działania i relacje: używaj czytelnych symboli Unicode: ≤, ≥, ≠, ≈, ≡, ±, ∓, · (mnożenie zamiast *), × (iloczyn wektorowy/kartezjański), ∘ (złożenie funkcji), ∞, →, ↦.
- Potęgi i indeksy dolne:
  * Dla prostych potęg i indeksów (cyfry, pojedyncze litery n, x, i, k, znaki +, -) używaj znaków Unicode: x², x³, 2ⁿ, 10⁻³, aₙ, x₀, x₁, eˣ.
  * Dla złożonych wykładników i indeksów, których nie da się czysto zapisać w Unicode, używaj nawiasów: e^(2x + 1), 2^(x² - 1), a_(n+1). Nie mieszaj uciętych indeksów górnych ze zwykłym tekstem.
- Ułamki: zapisuj w jednej linii z jednoznacznymi nawiasami: (x² + 1)/(x - 3), 1/2, sin(x)/x.
- Pierwiastki: √x, √(x² + 1), ∛(x - 1), wyższe stopnie jako ⁴√(x + 1) lub ⁿ√(a + b). Zawsze bierz złożone wyrażenia pod pierwiastkiem w nawias.
- Analiza matematyczna:
  * Granice: lim_(x→0) (sin x)/x, lim_(n→∞) aₙ, jednostronne: x→0⁺, x→0⁻.
  * Pochodne: f'(x), f''(x), f⁽ⁿ⁾(x), cząstkowe: ∂f/∂x, ∂²f/(∂x∂y).
  * Całki: ∫ f(x) dx, oznaczone: ∫_(0)^(π) sin(x) dx, wielokrotne: ∬_D, ∭_V.
  * Szeregi, sumy i iloczyny: ∑_(n=1)^(∞) 1/n², ∏_(k=1)^(n) k.
- Zbiory i logika: ∈, ∉, ⊂, ⊆, ∪, ∩, \, ∅, ℝ, ℕ, ℤ, ℚ, ℂ, ∀, ∃, ¬, ∧, ∨, ⇒, ⇔, przedziały np. (-∞, 2], ⟨a, b⟩.
- Algebra liniowa i geometria:
  * Macierze zapisuj zwarcie w jednej linii wierszami: [[1, 2], [3, 4]].
  * Wyznaczniki: det[[1, 2], [3, 4]].
  * Wektory, wartości bezwzględne i normy: [1, -2, 3], |x|, ‖v‖, ⊥, ∥, ∠.
- Układy równań i funkcje klamrowe: zapisuj w jednej linii rozdzielając warunki średnikiem w klamrach, np. { x + y = 2 ; 2x - y = 1 } lub f(x) = { x² dla x ≥ 0 ; -x dla x < 0 }.
- Litery greckie i inne symbole: zawsze używaj liter greckich (α, β, γ, δ, ε, θ, λ, μ, π, ρ, σ, φ, ω, Δ, Σ, Ω), podłoga/sufit: ⌊x⌋, ⌈x⌉, symbol Newtona: (n nad k).
""".strip()


def ai_parse_pdf_tasks(pdf_file):
    """Wysyła plik PDF do Gemini API i zwraca listę słowników"""
    pdf_bytes = pdf_file.read()
    if not pdf_bytes:
        return []

    client = genai.Client()
    response = client.models.generate_content(
        model=MODEL,
        contents=[
            types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"),
            PROMPT,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=TaskList,
            temperature=0.0
        ),
    )

    if not response.parsed:
        return []

    return [item.model_dump() for item in response.parsed.tasks]