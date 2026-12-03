import re
import pypdf

SUPERSCRIPT_MAP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


CHAR_REPLACEMENTS = {
    "∝§↕⌉∫∫⌉⨿⊓⊣↕": " ≤ ",
    "∝§}∇⌉⊣⊔⌉∇⌉⨿⊓⊣↕": " ≥ ",
    "⩽": " ≤ ",
    "⩾": " ≥ ",
    "\x14": " ≤ ",
    "\x15": " ≥ ",
    "\uf0a3": " ≤ ",
    "\uf0b3": " ≥ ",
    "\u2212": "-",
    "\u2223": "|",
    "\xa0": " ",
    "\ufffd": "",
}


def clean_math_text(text):
    """Zamienia błędne znaki z PDF na czytelne symbole, usuwa znaki sterujące i porządkuje spacje."""
    for bad_char, good_char in CHAR_REPLACEMENTS.items():
        text = text.replace(bad_char, good_char)

    cleaned_chars = [ch for ch in text if ord(ch) >= 32]
    text = "".join(cleaned_chars)

    return re.sub(r"\s+", " ", text).strip()


def format_powers(text):
    """Zamienia cyfry stojące bezpośrednio po literach lub nawiasie (np. x2) na indeks górny (x²)."""
    def replace_with_superscript(match):
        prefix = match.group(1)
        exponent = match.group(2).translate(SUPERSCRIPT_MAP)
        return prefix + exponent

    return re.sub(r"([a-zA-Z\)])(\d+)", replace_with_superscript, text)


def split_line_into_examples(line):
    """Rozdziela linię z wieloma podpunktami (np. a), b)) na osobne elementy, ignorując wnętrza nawiasów."""
    parts = []
    start = 0
    paren_depth = 0

    for i, ch in enumerate(line):
        if ch == "(": 
            paren_depth += 1
        elif ch == ")" and paren_depth > 0: 
            paren_depth -= 1

        if paren_depth == 0 and i > 0 and i + 1 < len(line):
            is_subpoint_letter = ("a" <= ch <= "z")
            next_is_bracket = (line[i + 1] == ")")
            prev_is_separator = (line[i - 1].isspace() or line[i - 1] in ",;.)")

            if is_subpoint_letter and next_is_bracket and prev_is_separator:
                fragment = line[start:i].strip()
                if fragment:
                    parts.append(fragment)
                start = i

    last_fragment = line[start:].strip()
    if last_fragment:
        parts.append(last_fragment)

    return parts


def extract_clean_lines(pdf_file):
    """Wyciąga tekst z PDF, czyści go i rozdziela podpunkty stojące w jednej linii."""
    reader = pypdf.PdfReader(pdf_file)
    lines = []

    for page in reader.pages:
        page_text = page.extract_text()
        if not page_text: 
            continue

        for raw_line in page_text.splitlines():
            cleaned_line = clean_math_text(raw_line)
            if not cleaned_line: 
                continue
            for part in split_line_into_examples(cleaned_line):
                lines.append(part)

    return lines


def build_task_items(task_number, description, examples):
    """Tworzy gotową listę słowników dla jednego zadania, czyści końcówki i formatuje potęgi."""
    if not task_number or not examples: 
        return []

    clean_description = format_powers(description.strip())+":"
    sorted_examples = sorted(examples, key=lambda example: example["label"])
    items = []

    for ex in sorted_examples:
        content = ex["content"].strip().rstrip(" .,;")
        content = format_powers(content)

        items.append({
            "task_number": task_number,
            "task_description": clean_description,
            "example_label": ex["label"],
            "example_content": content
        })

    return items


def parse_pdf_tasks(pdf_file):
    """Odczytuje plik PDF i zwraca listę słowników z zadaniami oraz ich podpunktami."""
    lines = extract_clean_lines(pdf_file)

    parsed_items = []
    current_task_number = None
    current_task_desc = ""
    current_examples = []

    for line in lines:
        # 1. Jeśli trafimy na sekcję ODPOWIEDZI, kończymy czytanie pliku
        if re.match(r"^ODPOWIEDZI\b", line, re.IGNORECASE): 
            break

        # 2. Pomijamy samotne numery stron (np. "1", "2")
        if line.isdigit(): 
            continue

        # 3. Sprawdzamy, czy linia zaczyna nowe zadanie (np. "2.1 Treść" lub "3.5. Treść")
        task_match = re.match(r"^(\d+\.\d+)\.?\s+(.+)$", line)
        if task_match:
            parsed_items.extend(build_task_items(current_task_number, current_task_desc, current_examples))
            current_task_number = task_match.group(1)
            current_task_desc = task_match.group(2).strip()
            current_examples = []
            continue

        # Pomijamy nagłówek dokumentu przed pierwszym zadaniem
        if not current_task_number: 
            continue

        # 4. Sprawdzamy, czy linia zaczyna nowy podpunkt (np. "a) 2", "b)-2", "f)")
        example_match = re.match(r"^([a-z]\))\s*(.*)$", line)
        if example_match:
            current_examples.append({
                "label": example_match.group(1),
                "content": example_match.group(2).strip()
            })
        else:
            # 5. Kolejna linia tekstu — dopisujemy do ostatniego podpunktu lub do opisu zadania
            if current_examples:
                current_examples[-1]["content"] += " " + line
            else:
                current_task_desc += " " + line

    parsed_items.extend(build_task_items(current_task_number, current_task_desc, current_examples))
    return parsed_items