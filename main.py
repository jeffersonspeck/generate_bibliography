# gtie_cite_gui.py
# -*- coding: utf-8 -*-

from __future__ import annotations

import json
import os
import re
import sys
import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional, Tuple

# ----------------------------
# Regras (configuráveis)
# ----------------------------

@dataclass
class Rules:
    # Autoria
    list_all_authors: bool = True  # sempre listar todos
    author_separator: str = "; "
    use_initials: bool = True
    particles: Tuple[str, ...] = ("de", "da", "do", "dos", "das", "d'", "du", "del", "la", "le", "van", "von")

    # Evento
    event_name_capitalize_first: bool = True
    event_name_keep_normal_case: bool = True

    # Local desconhecido
    avoid_sl: bool = True  # evitar [S.l.] e omitir local

    # Paginação
    pages_from_total_when_missing: bool = True  # se não há pages, mas há totalpages/numpages -> p. 1--N

    # Identificadores
    prefer_doi: bool = True
    include_url_when_no_doi: bool = True
    include_access_date_when_url: bool = True
    default_access_date: str = "03 fev. 2026"

    # Título
    title_normalize_allcaps: bool = True

    # Saída
    end_with_period: bool = True


def load_rules_json(path: str, rules: Rules) -> Rules:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    for k, v in data.items():
        if hasattr(rules, k):
            setattr(rules, k, v)
    return rules


# ----------------------------
# Utilitários
# ----------------------------

def squash_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def strip_outer_braces(s: str) -> str:
    s = (s or "").strip()
    if len(s) >= 2 and ((s[0] == "{" and s[-1] == "}") or (s[0] == '"' and s[-1] == '"')):
        return s[1:-1].strip()
    return s


def unbrace_bibtex(s: str) -> str:
    return (s or "").replace("{", "").replace("}", "")


def maybe_normalize_allcaps_title(title: str) -> str:
    t = squash_spaces(unbrace_bibtex(strip_outer_braces(title)))
    letters = [c for c in t if c.isalpha()]
    if not letters:
        return t
    upper = sum(1 for c in letters if c.isupper())
    ratio = upper / max(len(letters), 1)
    if ratio >= 0.80:
        t = t.lower()
        for i, ch in enumerate(t):
            if ch.isalpha():
                t = t[:i] + ch.upper() + t[i+1:]
                break
    return t

def maybe_normalize_allcaps_booktitle(booktitle: str) -> str:
    t = squash_spaces(unbrace_bibtex(strip_outer_braces(booktitle)))
    letters = [c for c in t if c.isalpha()]
    if not letters:
        return t
    upper = sum(1 for c in letters if c.isupper())
    ratio = upper / max(len(letters), 1)
    if ratio >= 0.80:
        t = t.lower()
        for i, ch in enumerate(t):
            if ch.isalpha():
                t = t[:i] + ch.upper() + t[i+1:]
                break
    return t


# ----------------------------
# Autores: "SOBRENOME, Iniciais"
# ----------------------------

def initials_of(given: str) -> str:
    parts = [p for p in re.split(r"[\s\-]+", given.strip()) if p]
    inits = []
    for p in parts:
        p_clean = re.sub(r"[^A-Za-zÀ-ÖØ-öø-ÿ]", "", p)
        if p_clean:
            inits.append(p_clean[0].upper() + ".")
    return " ".join(inits)


def parse_person_name(name: str, rules: Rules) -> str:
    name = squash_spaces(unbrace_bibtex(strip_outer_braces(name)))
    if not name:
        return ""

    # "Last, First"
    if "," in name:
        last, first = [s.strip() for s in name.split(",", 1)]
        last_up = last.upper()
        first_part = first.strip()
        if rules.use_initials:
            if re.search(r"\b[A-Za-z]\.", first_part):
                first_fmt = squash_spaces(first_part)
            else:
                first_fmt = initials_of(first_part)
        else:
            first_fmt = first_part
        return f"{last_up}, {first_fmt}".strip().rstrip(",")

    # "First Last"
    tokens = name.split()
    if len(tokens) == 1:
        return tokens[0].upper()

    last = tokens[-1]
    particle = ""
    if len(tokens) >= 2 and tokens[-2].lower() in rules.particles:
        particle = tokens[-2].lower()
        given_tokens = tokens[:-2]
    else:
        given_tokens = tokens[:-1]

    given = " ".join(given_tokens).strip()
    given_fmt = initials_of(given) if (rules.use_initials and given) else given

    if particle:
        return f"{last.upper()}, {given_fmt} {particle}".strip()
    return f"{last.upper()}, {given_fmt}".strip()


def format_authors(authors_field: str, rules: Rules) -> str:
    authors_field = squash_spaces(authors_field)
    if not authors_field:
        return ""
    authors_raw = [a.strip() for a in authors_field.split(" and ") if a.strip()]
    authors_fmt = [parse_person_name(a, rules) for a in authors_raw]

    # ABNT permitiria et al. (4+), mas exige todos
    if not rules.list_all_authors and len(authors_fmt) >= 4:
        return f"{authors_fmt[0]} et al."
    return rules.author_separator.join(authors_fmt)


# ----------------------------
# Paginação
# ----------------------------

def format_pages(entry: Dict[str, str], rules: Rules) -> str:
    pages = squash_spaces(entry.get("pages", ""))
    if pages:
        pages = pages.replace("-", "--")
        pages = re.sub(r"\s*--\s*", "--", pages)
        return f"p. {pages}"

    eid = squash_spaces(entry.get("eid", "") or entry.get("elocationid", "") or entry.get("article-number", ""))
    if eid:
        return eid

    if rules.pages_from_total_when_missing:
        total = entry.get("totalpages") or entry.get("numpages") or entry.get("pagetotal")
        total = squash_spaces(str(total or ""))
        if total.isdigit():
            return f"p. 1--{total}"

    return ""


# ----------------------------
# Evento
# ----------------------------

def normalize_event_name(booktitle: str, rules: Rules) -> str:
    t = squash_spaces(unbrace_bibtex(strip_outer_braces(booktitle)))
    if not t:
        return ""
    if rules.event_name_capitalize_first:
        t = t[0].upper() + t[1:]
    return t


# ----------------------------
# Campos comuns
# ----------------------------

def pick(entry: Dict[str, str], *keys: str) -> str:
    for k in keys:
        v = entry.get(k)
        if v:
            return squash_spaces(unbrace_bibtex(strip_outer_braces(str(v))))
    return ""


def format_doi_url(entry: Dict[str, str], rules: Rules) -> str:
    doi = pick(entry, "doi")
    url = pick(entry, "url", "howpublished")
    parts = []
    if rules.prefer_doi and doi:
        parts.append(f"DOI: {doi}.")
    elif url and rules.include_url_when_no_doi:
        parts.append(f"Disponível em: <{url}>.")
        if rules.include_access_date_when_url:
            parts.append(f"Acesso em: {rules.default_access_date}.")
    elif doi and not rules.prefer_doi:
        parts.append(f"DOI: {doi}.")
    return " ".join(parts).strip()


def maybe_end_period(s: str, rules: Rules) -> str:
    s = s.strip()
    if not s:
        return s
    if rules.end_with_period and not s.endswith("."):
        return s + "."
    return s


# ----------------------------
# Formatação por tipo (BibTeX)
# ----------------------------

def format_article(entry: Dict[str, str], rules: Rules) -> str:
    authors = format_authors(pick(entry, "author"), rules)
    title = pick(entry, "title")
    if rules.title_normalize_allcaps:
        title = maybe_normalize_allcaps_title(title)

    journal = pick(entry, "journal")
    year = pick(entry, "year")
    vol = pick(entry, "volume")
    num = pick(entry, "number", "issue")
    pages_or_eid = format_pages(entry, rules)

    chunks = []
    if authors: chunks.append(f"{authors}.")
    if title: chunks.append(f"{title}.")
    if journal: chunks.append(f"{journal},")

    vnpy = []
    if vol: vnpy.append(f"v. {vol}")
    if num: vnpy.append(f"n. {num}")
    if pages_or_eid:
        vnpy.append(pages_or_eid if not pages_or_eid.startswith("p.") else pages_or_eid)
    if year: vnpy.append(year)
    if vnpy: chunks.append(", ".join(vnpy) + ".")

    tail = format_doi_url(entry, rules)
    if tail: chunks.append(tail)
    return squash_spaces(" ".join(chunks))


def format_book(entry: Dict[str, str], rules: Rules) -> str:
    authors = format_authors(pick(entry, "author", "editor"), rules)
    title = pick(entry, "title")
    if rules.title_normalize_allcaps:
        title = maybe_normalize_allcaps_title(title)

    edition = pick(entry, "edition")
    address = pick(entry, "address", "location")
    publisher = pick(entry, "publisher", "institution")
    year = pick(entry, "year")

    chunks = []
    if authors: chunks.append(f"{authors}.")
    if title: chunks.append(f"{title}.")
    if edition: chunks.append(f"{edition}. ed.")

    if address and not (rules.avoid_sl and address.lower() in ("s.l.", "[s.l.]", "s.l")):
        if publisher and year:
            chunks.append(f"{address}: {publisher}, {year}.")
        elif year:
            chunks.append(f"{address}, {year}.")
    else:
        if publisher and year:
            chunks.append(f"{publisher}, {year}.")
        elif year:
            chunks.append(f"{year}.")

    tail = format_doi_url(entry, rules)
    if tail: chunks.append(tail)
    return squash_spaces(" ".join(chunks))


def format_incollection(entry: Dict[str, str], rules: Rules) -> str:
    authors = format_authors(pick(entry, "author"), rules)
    title = pick(entry, "title")
    if rules.title_normalize_allcaps:
        title = maybe_normalize_allcaps_title(title)

    booktitle = pick(entry, "booktitle")
    if rules.title_normalize_allcaps:
        booktitle = maybe_normalize_allcaps_booktitle(booktitle)    
    editor = format_authors(pick(entry, "editor"), rules)
    edition = pick(entry, "edition")
    address = pick(entry, "address", "location")
    publisher = pick(entry, "publisher", "institution")
    year = pick(entry, "year")
    pages = format_pages(entry, rules)

    chunks = []
    if authors: chunks.append(f"{authors}.")
    if title: chunks.append(f"{title}.")
    in_parts = []
    in_parts.append(f"In: {editor} (org.)." if editor else "In:")
    if booktitle:
        bt = maybe_normalize_allcaps_title(booktitle) if rules.title_normalize_allcaps else booktitle
        in_parts.append(f"{bt}.")
    if edition: in_parts.append(f"{edition}. ed.")
    if address and not (rules.avoid_sl and address.lower() in ("s.l.", "[s.l.]", "s.l")):
        if publisher and year:
            in_parts.append(f"{address}: {publisher}, {year}.")
        elif year:
            in_parts.append(f"{address}, {year}.")
    else:
        if publisher and year: in_parts.append(f"{publisher}, {year}.")
        elif year: in_parts.append(f"{year}.")

    if pages:
        in_parts.append(pages + ".")
    chunks.append(" ".join(in_parts).strip())

    tail = format_doi_url(entry, rules)
    if tail: chunks.append(tail)
    return squash_spaces(" ".join(chunks))


def format_inproceedings(entry: Dict[str, str], rules: Rules) -> str:
    authors = format_authors(pick(entry, "author"), rules)
    title = pick(entry, "title")
    if rules.title_normalize_allcaps:
        title = maybe_normalize_allcaps_title(title)

    booktitle = normalize_event_name(pick(entry, "booktitle"), rules)
    if rules.title_normalize_allcaps:
        booktitle = maybe_normalize_allcaps_booktitle(booktitle)       
    year = pick(entry, "year")
    edition = pick(entry, "edition")
    address = pick(entry, "address", "location")
    publisher = pick(entry, "publisher", "organization", "institution")
    pages = format_pages(entry, rules)

    chunks = []
    if authors: chunks.append(f"{authors}.")
    if title: chunks.append(f"{title}.")

    # In: Evento, edição, ano, cidade.
    parts = []
    if booktitle: parts.append(booktitle)
    if edition: parts.append(edition)
    if year: parts.append(year)
    if address and not (rules.avoid_sl and address.lower() in ("s.l.", "[s.l.]", "s.l")):
        parts.append(address)
    if parts:
        chunks.append("In: " + ", ".join(parts) + ".")
    else:
        chunks.append("In:.")

    # Anais [...]. Cidade: Editora, ano. p. xx--yy.
    tail = []
    if address and not (rules.avoid_sl and address.lower() in ("s.l.", "[s.l.]", "s.l")):
        if publisher and year:
            tail.append(f"Anais [...]. {address}: {publisher}, {year}.")
        elif year:
            tail.append(f"Anais [...]. {address}, {year}.")
    else:
        if publisher and year:
            tail.append(f"Anais [...]. {publisher}, {year}.")
        elif year:
            tail.append(f"Anais [...]. {year}.")

    if pages:
        tail.append(pages + ".")

    if tail:
        chunks.append(" ".join(tail).strip())

    idline = format_doi_url(entry, rules)
    if idline: chunks.append(idline)

    return squash_spaces(" ".join(chunks))


def format_techreport(entry: Dict[str, str], rules: Rules) -> str:
    institution = pick(entry, "institution", "organization", "publisher")
    authors = format_authors(pick(entry, "author"), rules)
    title = pick(entry, "title")
    if rules.title_normalize_allcaps:
        title = maybe_normalize_allcaps_title(title)
    number = pick(entry, "number")
    year = pick(entry, "year")

    chunks = []
    head = institution or authors
    if head: chunks.append(f"{head}.")
    if title: chunks.append(f"{title}.")
    if number:
        chunks.append(f"Relatório técnico n. {number}, {year}.")
    elif year:
        chunks.append(f"{year}.")

    tail = format_doi_url(entry, rules)
    if tail: chunks.append(tail)
    return squash_spaces(" ".join(chunks))


def format_misc(entry: Dict[str, str], rules: Rules) -> str:
    author_or_org = pick(entry, "author", "organization", "institution")
    # se vier "and", trata como autores
    if " and " in author_or_org:
        author_or_org = format_authors(author_or_org, rules)
    title = pick(entry, "title")
    if rules.title_normalize_allcaps:
        title = maybe_normalize_allcaps_title(title)
    year = pick(entry, "year")

    chunks = []
    if author_or_org: chunks.append(f"{author_or_org}.")
    if title: chunks.append(f"{title}.")
    if year: chunks.append(f"{year}.")
    tail = format_doi_url(entry, rules)
    if tail: chunks.append(tail)
    return squash_spaces(" ".join(chunks))


def format_entry(entry: Dict[str, str], rules: Rules) -> str:
    etype = (entry.get("ENTRYTYPE") or entry.get("entrytype") or "").lower()
    if etype == "article":
        return maybe_end_period(format_article(entry, rules), rules)
    if etype == "book":
        return maybe_end_period(format_book(entry, rules), rules)
    if etype == "incollection":
        return maybe_end_period(format_incollection(entry, rules), rules)
    if etype in ("inproceedings", "conference"):
        return maybe_end_period(format_inproceedings(entry, rules), rules)
    if etype in ("techreport", "report"):
        return maybe_end_period(format_techreport(entry, rules), rules)
    return maybe_end_period(format_misc(entry, rules), rules)


# ----------------------------
# Parser BibTeX (bibtexparser se disponível; fallback mínimo)
# ----------------------------

def try_parse_with_bibtexparser(text: str) -> Optional[List[Dict[str, str]]]:
    try:
        import bibtexparser  # pip install bibtexparser
        from bibtexparser.bparser import BibTexParser
        parser = BibTexParser(common_strings=True)
        db = bibtexparser.loads(text, parser=parser)
        out = []
        for e in db.entries:
            out.append({k: str(v) for k, v in e.items()})
        return out
    except Exception:
        return None


def parse_bibtex_minimal(text: str) -> List[Dict[str, str]]:
    text = text.strip()
    entries = []
    blocks = re.findall(r"@(\w+)\s*\{\s*([^,]+)\s*,(.*?)\n\}", text, flags=re.S | re.I)
    for etype, key, body in blocks:
        entry: Dict[str, str] = {"ENTRYTYPE": etype.strip(), "ID": key.strip()}
        i = 0
        buf = ""
        depth = 0
        in_quote = False
        fields = []
        while i < len(body):
            ch = body[i]
            buf += ch
            if ch == '"' and (i == 0 or body[i-1] != "\\"):
                in_quote = not in_quote
            elif not in_quote:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth = max(depth - 1, 0)
                elif ch == "," and depth == 0:
                    fields.append(buf[:-1].strip())
                    buf = ""
            i += 1
        if buf.strip():
            fields.append(buf.strip())

        for f in fields:
            if "=" not in f:
                continue
            k, v = f.split("=", 1)
            entry[k.strip().lower()] = v.strip()
        entries.append(entry)
    return entries


def parse_bibtex(text: str) -> List[Dict[str, str]]:
    parsed = try_parse_with_bibtexparser(text)
    if parsed:
        return parsed
    return parse_bibtex_minimal(text)


# ----------------------------
# LaTeX output helper
# ----------------------------

def latex_escape(s: str) -> str:
    # escape mínimo para \bibitem
    repl = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(repl.get(ch, ch) for ch in s)


def to_thebibliography(formatted: List[Tuple[str, str]]) -> str:
    # formatted: [(key, ref)]
    items = []
    for key, ref in formatted:
        items.append(rf"\bibitem{{{latex_escape(key)}}} {latex_escape(ref)}")
    return "\\begin{thebibliography}{99}\n" + "\n\n".join(items) + "\n\\end{thebibliography}\n"


# ----------------------------
# GUI
# ----------------------------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cite — Gerador de referências")
        self.geometry("1100x800")

        self.rules = Rules()
        self.loaded_rules_path: Optional[str] = None

        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")

        ttk.Button(top, text="Abrir .bib...", command=self.open_bib).pack(side="left")
        ttk.Button(top, text="Carregar rules.json...", command=self.load_rules).pack(side="left", padx=(8, 0))
        ttk.Button(top, text="Restaurar regras padrão", command=self.reset_rules).pack(side="left", padx=(8, 0))

        ttk.Label(top, text="Saída:").pack(side="left", padx=(20, 5))
        self.out_mode = tk.StringVar(value="text")
        ttk.Radiobutton(top, text="Texto", variable=self.out_mode, value="text").pack(side="left")
        ttk.Radiobutton(top, text="LaTeX (thebibliography)", variable=self.out_mode, value="latex").pack(side="left")

        ttk.Button(top, text="Gerar", command=self.generate).pack(side="right")
        ttk.Button(top, text="Copiar saída", command=self.copy_output).pack(side="right", padx=(0, 8))
        ttk.Button(top, text="Salvar saída...", command=self.save_output).pack(side="right", padx=(0, 8))

        mid = ttk.Panedwindow(self, orient="horizontal")
        mid.pack(fill="both", expand=True, padx=10, pady=10)

        left = ttk.Frame(mid, padding=8)
        right = ttk.Frame(mid, padding=8)
        mid.add(left, weight=1)
        mid.add(right, weight=1)

        # Entrada BibTeX
        ttk.Label(left, text="Entrada BibTeX (cole aqui ou abra um arquivo .bib):").pack(anchor="w")
        self.in_text = tk.Text(left, wrap="none", height=20)
        self.in_text.pack(fill="both", expand=True, pady=(6, 10))

        # Campos manuais
        manual = ttk.LabelFrame(left, text="Entrada manual — gera 1 referência", padding=8)
        manual.pack(fill="x")

        self.m_type = tk.StringVar(value="article")
        ttk.Label(manual, text="Tipo:").grid(row=0, column=0, sticky="w")
        ttk.Combobox(manual, textvariable=self.m_type, values=[
            "article", "book", "inproceedings", "incollection", "techreport", "misc"
        ], width=18, state="readonly").grid(row=0, column=1, sticky="w", padx=(6, 16))

        self.m_id = tk.StringVar(value="ref1")
        ttk.Label(manual, text="ID:").grid(row=0, column=2, sticky="w")
        ttk.Entry(manual, textvariable=self.m_id, width=18).grid(row=0, column=3, sticky="w", padx=(6, 0))

        self.m_author = tk.StringVar()
        ttk.Label(manual, text="Autor(es) (BibTeX: 'Nome and Nome'):").grid(row=1, column=0, sticky="w", pady=(8, 0), columnspan=2)
        ttk.Entry(manual, textvariable=self.m_author).grid(row=1, column=2, sticky="we", pady=(8, 0), columnspan=2, padx=(6, 0))

        self.m_title = tk.StringVar()
        ttk.Label(manual, text="Título:").grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_title).grid(row=2, column=1, sticky="we", pady=(8, 0), columnspan=3, padx=(6, 0))

        self.m_year = tk.StringVar()
        ttk.Label(manual, text="Ano:").grid(row=3, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_year, width=10).grid(row=3, column=1, sticky="w", pady=(8, 0), padx=(6, 16))

        self.m_journal = tk.StringVar()
        ttk.Label(manual, text="Journal/Booktitle:").grid(row=3, column=2, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_journal).grid(row=3, column=3, sticky="we", pady=(8, 0), padx=(6, 0))

        self.m_volume = tk.StringVar()
        self.m_number = tk.StringVar()
        self.m_pages = tk.StringVar()
        self.m_totalpages = tk.StringVar()
        self.m_doi = tk.StringVar()
        self.m_url = tk.StringVar()
        self.m_address = tk.StringVar()
        self.m_publisher = tk.StringVar()
        self.m_edition = tk.StringVar()

        row = 4
        ttk.Label(manual, text="Volume:").grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_volume, width=10).grid(row=row, column=1, sticky="w", pady=(8, 0), padx=(6, 16))
        ttk.Label(manual, text="Número:").grid(row=row, column=2, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_number, width=10).grid(row=row, column=3, sticky="w", pady=(8, 0), padx=(6, 0))

        row += 1
        ttk.Label(manual, text="Pages (107--126):").grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_pages, width=14).grid(row=row, column=1, sticky="w", pady=(8, 0), padx=(6, 16))
        ttk.Label(manual, text="Total pages (12):").grid(row=row, column=2, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_totalpages, width=10).grid(row=row, column=3, sticky="w", pady=(8, 0), padx=(6, 0))

        row += 1
        ttk.Label(manual, text="DOI:").grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_doi).grid(row=row, column=1, sticky="we", pady=(8, 0), padx=(6, 16), columnspan=1)
        ttk.Label(manual, text="URL:").grid(row=row, column=2, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_url).grid(row=row, column=3, sticky="we", pady=(8, 0), padx=(6, 0))

        row += 1
        ttk.Label(manual, text="Local (cidade):").grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_address).grid(row=row, column=1, sticky="we", pady=(8, 0), padx=(6, 16))
        ttk.Label(manual, text="Editora/Inst.:").grid(row=row, column=2, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_publisher).grid(row=row, column=3, sticky="we", pady=(8, 0), padx=(6, 0))

        row += 1
        ttk.Label(manual, text="Edição (3, 2, etc.):").grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(manual, textvariable=self.m_edition, width=10).grid(row=row, column=1, sticky="w", pady=(8, 0), padx=(6, 16))

        manual.columnconfigure(1, weight=1)
        manual.columnconfigure(3, weight=1)

        # Saída
        ttk.Label(right, text="Saída:").pack(anchor="w")
        self.out_text = tk.Text(right, wrap="word")
        self.out_text.pack(fill="both", expand=True, pady=(6, 0))

    # -------- actions --------

    def open_bib(self):
        path = filedialog.askopenfilename(
            title="Abrir arquivo .bib",
            filetypes=[("BibTeX", "*.bib"), ("Todos", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.in_text.delete("1.0", "end")
                self.in_text.insert("1.0", f.read())
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao abrir arquivo:\n{e}")

    def load_rules(self):
        path = filedialog.askopenfilename(
            title="Carregar rules.json",
            filetypes=[("JSON", "*.json"), ("Todos", "*.*")]
        )
        if not path:
            return
        try:
            self.rules = load_rules_json(path, self.rules)
            self.loaded_rules_path = path
            messagebox.showinfo("Regras carregadas", f"Regras aplicadas de:\n{path}")
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao carregar regras:\n{e}")

    def reset_rules(self):
        self.rules = Rules()
        self.loaded_rules_path = None
        messagebox.showinfo("OK", "Regras restauradas para o padrão.")

    def _collect_manual_entry(self) -> Optional[Dict[str, str]]:
        # se nada foi preenchido, retorna None
        if not any([
            self.m_author.get().strip(),
            self.m_title.get().strip(),
            self.m_year.get().strip(),
            self.m_journal.get().strip(),
        ]):
            return None

        et = self.m_type.get().strip()
        entry: Dict[str, str] = {"ENTRYTYPE": et, "ID": self.m_id.get().strip() or "ref1"}
        if self.m_author.get().strip(): entry["author"] = self.m_author.get().strip()
        if self.m_title.get().strip(): entry["title"] = self.m_title.get().strip()
        if self.m_year.get().strip(): entry["year"] = self.m_year.get().strip()

        # campos específicos
        if et == "article":
            if self.m_journal.get().strip(): entry["journal"] = self.m_journal.get().strip()
            if self.m_volume.get().strip(): entry["volume"] = self.m_volume.get().strip()
            if self.m_number.get().strip(): entry["number"] = self.m_number.get().strip()
        elif et in ("inproceedings", "conference"):
            if self.m_journal.get().strip(): entry["booktitle"] = self.m_journal.get().strip()
            if self.m_edition.get().strip(): entry["edition"] = self.m_edition.get().strip()
            if self.m_address.get().strip(): entry["address"] = self.m_address.get().strip()
            if self.m_publisher.get().strip(): entry["publisher"] = self.m_publisher.get().strip()
        elif et in ("book", "incollection"):
            if self.m_address.get().strip(): entry["address"] = self.m_address.get().strip()
            if self.m_publisher.get().strip(): entry["publisher"] = self.m_publisher.get().strip()
            if self.m_edition.get().strip(): entry["edition"] = self.m_edition.get().strip()
            if et == "incollection" and self.m_journal.get().strip():
                entry["booktitle"] = self.m_journal.get().strip()

        # paginação
        if self.m_pages.get().strip(): entry["pages"] = self.m_pages.get().strip()
        if self.m_totalpages.get().strip(): entry["totalpages"] = self.m_totalpages.get().strip()

        # identificadores
        if self.m_doi.get().strip(): entry["doi"] = self.m_doi.get().strip()
        if self.m_url.get().strip(): entry["url"] = self.m_url.get().strip()

        return entry

    def generate(self):
        bib = self.in_text.get("1.0", "end").strip()
        manual_entry = self._collect_manual_entry()

        entries: List[Dict[str, str]] = []
        if bib:
            try:
                entries.extend(parse_bibtex(bib))
            except Exception as e:
                messagebox.showerror("Erro", f"Falha ao interpretar BibTeX:\n{e}")
                return
        if manual_entry:
            entries.append(manual_entry)

        if not entries:
            messagebox.showwarning("Nada para gerar", "Cole um BibTeX, abra um .bib, ou preencha os campos manuais.")
            return

        formatted: List[Tuple[str, str]] = []
        for e in entries:
            key = e.get("ID") or "ref"
            ref = format_entry(e, self.rules)
            formatted.append((key, ref))

        if self.out_mode.get() == "latex":
            out = to_thebibliography(formatted)
        else:
            out = "\n".join([f"[{k}] {r}" for k, r in formatted])

        self.out_text.delete("1.0", "end")
        self.out_text.insert("1.0", out)

    def copy_output(self):
        out = self.out_text.get("1.0", "end").strip()
        if not out:
            return
        self.clipboard_clear()
        self.clipboard_append(out)
        self.update()
        messagebox.showinfo("Copiado", "Saída copiada para a área de transferência.")

    def save_output(self):
        out = self.out_text.get("1.0", "end").strip()
        if not out:
            messagebox.showwarning("Nada para salvar", "Gere a saída antes de salvar.")
            return
        ext = ".tex" if self.out_mode.get() == "latex" else ".txt"
        path = filedialog.asksaveasfilename(
            title="Salvar saída",
            defaultextension=ext,
            filetypes=[("LaTeX", "*.tex"), ("Texto", "*.txt"), ("Todos", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(out + "\n")
            messagebox.showinfo("Salvo", f"Arquivo salvo em:\n{path}")
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao salvar:\n{e}")


if __name__ == "__main__":
    # dica: se estiver empacotado (PyInstaller), evita escalonar DPI estranho
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    app = App()
    app.mainloop()
