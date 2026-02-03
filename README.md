# Cite — Gerador de referências

Aplicativo com **interface gráfica (Tkinter)** para gerar referências bibliográficas a partir de:
- **BibTeX** (colar no campo ou abrir arquivo `.bib`)
- **Entrada manual** (preencher campos no formulário)

O objetivo é padronizar referências, como:
- **listar todos os autores** (mesmo com 4+ autores);
- normalização de **títulos** (evita CAIXA ALTA integral);
- regras de **paginação** quando a fonte não traz páginas;
- **eventos** em *normal case* com primeira letra maiúscula.

---

## 1) Estrutura do projeto

- `main.py` — aplicativo com GUI (Tkinter), parser BibTeX, regras configuráveis, exportação TXT/LaTeX.
- `rules.json` (opcional) — sobrescreve regras padrão sem alterar o código.

---

## 2) Requisitos

- **Python 3.10+** (recomendado).
- Dependências opcionais:
  - `bibtexparser` (melhora compatibilidade com BibTeX real; sem ele o app usa um parser mínimo).
  - `pyinstaller` (para gerar executável no Windows).

Instalação opcional de dependências:

```bash
python -m pip install bibtexparser
python -m pip install pyinstaller
```

---

## 3) Como executar (modo desenvolvimento)

Na pasta do projeto:

```bash
python main.py
```
---

## 4) Como gerar executável (Windows)

### 4.1 Instalar o PyInstaller
```bat
py -m pip install --upgrade pip
py -m pip install pyinstaller
```

### 4.2 Gerar o `.exe`
```bat
python -m PyInstaller --onefile --noconsole main.py
```

Saída:
- `dist\main.exe`

---

## 5) Como usar o aplicativo

### 5.1 Entrada por BibTeX
1. Clique **“Abrir .bib...”** e selecione um arquivo; **ou**
2. Cole o conteúdo BibTeX no painel “Entrada BibTeX”.

Depois clique **“Gerar”**.

### 5.2 Entrada manual (1 referência)
Preencha os campos no bloco “Entrada manual” e clique **“Gerar”**.

> Dica: você pode misturar: colar BibTeX + preencher manual; o app gera todas as referências.

### 5.3 Saída
Você pode escolher:
- **Texto** (padrão): saída em linhas `[key] Referência...`
- **LaTeX (thebibliography)**: gera um bloco pronto para colar em `.tex`

Botões:
- **Copiar saída** — copia para a área de transferência
- **Salvar saída...** — salva em `.txt` ou `.tex`

---

## 6) Regras configuráveis via `rules.json`

Por padrão, o aplicativo já vem configurado para o **padrão O Grupo de Pesquisa em Tecnologia, Inovação e Ensino (GTIE/Unioeste)**.  
Se você quiser ajustar sem editar o Python, crie um `rules.json` e carregue pelo botão **“Carregar rules.json...”**.

### 6.1 Parâmetros aceitos

Abaixo estão **todas as chaves aceitas** no `rules.json` (os nomes devem ser exatamente estes):

| Chave | Tipo | Padrão | O que faz |
|------|------|--------|-----------|
| `list_all_authors` | boolean | `true` | Se `true`, lista **todos** os autores (regra GTIE). Se `false`, permite “et al.” para 4+ autores. |
| `author_separator` | string | `"; "` | Separador entre autores formatados. Ex.: `"; "` |
| `use_initials` | boolean | `true` | Se `true`, converte prenomes em iniciais (ex.: “Jefferson Rodrigo” → “J. R.”). |
| `particles` | array de strings | `["de","da","do","dos","das","d'","du","del","la","le","van","von"]` | Lista de partículas tratadas como “de/da/dos…”. Ex.: “de Oliveira” → `OLIVEIRA, ... de` |
| `event_name_capitalize_first` | boolean | `true` | Força **primeira letra maiúscula** no nome do evento (mantendo o resto como veio). |
| `event_name_keep_normal_case` | boolean | `true` | Mantém “normal case” (não força UPPER/TITLECASE). |
| `avoid_sl` | boolean | `true` | Evita `S.l.` / `[S.l.]`. Se local desconhecido, omite o local. |
| `pages_from_total_when_missing` | boolean | `true` | Se **não há `pages`**, mas há `totalpages`/`numpages`, gera `p. 1--N`. |
| `prefer_doi` | boolean | `true` | Se `true`, usa DOI quando disponível (e não imprime URL se DOI existir). |
| `include_url_when_no_doi` | boolean | `true` | Se DOI não existir e houver URL, inclui “Disponível em: <...>”. |
| `include_access_date_when_url` | boolean | `true` | Se incluir URL, inclui também “Acesso em: ...”. |
| `default_access_date` | string | `"03 fev. 2026"` | Data padrão para “Acesso em”. Você pode colocar a data do dia. |
| `title_normalize_allcaps` | boolean | `true` | Se o título vier MAJORITARIAMENTE EM CAIXA ALTA, normaliza para frase (heurística). |
| `end_with_period` | boolean | `true` | Garante ponto final ao final da referência. |

> Observação: chaves desconhecidas no JSON são ignoradas (não causam erro), mas também não têm efeito.

### 6.2 Exemplo de `rules.json`

```json
{
  "list_all_authors": true,
  "author_separator": "; ",
  "avoid_sl": true,
  "pages_from_total_when_missing": true,
  "prefer_doi": true,
  "include_url_when_no_doi": true,
  "include_access_date_when_url": true,
  "default_access_date": "03 fev. 2026",
  "title_normalize_allcaps": true
}
```

---

## 7) Campos BibTeX reconhecidos (principais)

O aplicativo interpreta as entradas BibTeX mais comuns:

### `@article`
Campos usados:
- `author`, `title`, `journal`, `volume`, `number`, `pages`, `year`, `doi`, `url`
- Alternativas: `eid`, `elocationid`, `totalpages`, `numpages`

### `@inproceedings` / `@conference`
Campos usados:
- `author`, `title`, `booktitle` (nome do evento), `edition`, `address`, `publisher`/`organization`, `pages`, `year`, `doi`, `url`

### `@book`
Campos usados:
- `author` (ou `editor`), `title`, `edition`, `address`, `publisher`, `year`, `doi`, `url`

### `@incollection` (capítulo)
Campos usados:
- `author`, `title`, `editor`, `booktitle`, `edition`, `address`, `publisher`, `pages`, `year`, `doi`, `url`

### `@techreport` / `@report`
Campos usados:
- `institution`/`organization`/`publisher`, `author`, `title`, `number`, `year`, `doi`, `url`

---

## 8) Solução de problemas

### “pyinstaller não é reconhecido”
Use a execução via módulo:

```bat
python -m pip install pyinstaller
python -m PyInstaller --onefile --noconsole main.py
```

### Acentos não aparecem no `.exe` / saída
- Salve os arquivos `.py` e `.bib` em **UTF-8**.
- O script já define `# -*- coding: utf-8 -*-`.

### BibTeX complexo não parseia bem
Instale o `bibtexparser`:

```bash
python -m pip install bibtexparser
```

Sem ele, o programa usa um parser mínimo (bom para casos simples, mas não cobre 100% do BibTeX).

---
