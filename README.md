# Local LLM Paper Indexer

`local-llm-paper-indexer` is a small example project showing how to use a local LLM as one step in a safe Python automation pipeline.

It scans a folder of PDFs, extracts text from the first few pages, asks a local LLM to infer structured metadata, validates the result, suggests a safe filename, and optionally stores the result in a SQLite database.

The project is designed as a public teaching example for using LLMs responsibly in Python workflows.

## What this project demonstrates

* Modern Python packaging with `pyproject.toml`
* PDF text extraction using `pypdf`
* Direct HTTP calls to a local Ollama model
* Structured metadata validation with Pydantic
* Safe filename generation
* Dry-run first workflow
* Optional copy/rename mode
* SQLite metadata storage
* Stage-level profiling for local benchmarking
* Simple speed comparisons across local LLMs and prompt sizes

## Safety model

The LLM does not rename files directly.

Instead, the pipeline is:

```text
PDF folder
  -> Python extracts text
  -> Python trims the extracted text to a configurable word limit
  -> Local LLM suggests structured metadata
  -> Pydantic validates the metadata
  -> Python builds a safe filename
  -> Python optionally copies or renames the PDF
  -> Python writes metadata to SQLite
```

By default, the tool runs in dry-run mode and does not change files or create database entries.

## Requirements

* Python 3.10+
* Ollama installed and running locally
* At least one local Ollama model, for example:

  * `llama3.1:latest`
  * `mistral:latest`

Check available models:

```bash
ollama list
```

Start Ollama if needed:

```bash
ollama serve
```

## Installation

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Install the package in editable mode:

```bash
pip install -e ".[dev,benchmark]"
```

## Download the example bioRxiv test set

This repository does not commit downloaded PDFs.

Instead, it includes a small TOML file listing public bioRxiv PDFs and a downloader script.

Download the test PDFs:

```bash
python scripts/download_biorxiv_test_set.py
```

This creates:

```text
data/biorxiv/
```

The `data/` folder is ignored by Git.

## Dry-run scan

Run the scanner without changing files or writing a database:

```bash
paper-indexer scan data/biorxiv --dry-run --model llama3.1:latest
```

Expected behaviour:

* The tool finds PDFs
* Text is extracted from each PDF
* The local LLM suggests metadata
* Suggested filenames are printed
* No PDFs are copied or renamed
* No SQLite database is written

You can control how much extracted text is sent to the LLM:

```bash
paper-indexer scan data/biorxiv \
  --dry-run \
  --model llama3.1:latest \
  --max-words 500
```

The default is:

```text
--max-words 1000
```

## Safe end-to-end test

To test the full workflow while preserving the original PDFs, use `--apply --copy`:

```bash
paper-indexer scan data/biorxiv \
  --apply \
  --copy \
  --model llama3.1:latest
```

This should create:

```text
paper_index.sqlite
```

and copied PDFs with generated filenames.

Check that the database exists:

```bash
ls -lh *.sqlite
```

Check the database tables:

```bash
sqlite3 paper_index.sqlite ".tables"
```

Expected table:

```text
pdf_metadata
```

Check the number of indexed PDFs:

```bash
sqlite3 paper_index.sqlite "SELECT COUNT(*) FROM pdf_metadata;"
```

View extracted metadata:

```bash
sqlite3 paper_index.sqlite "SELECT year, title, new_filename FROM pdf_metadata;"
```

## Benchmarking

The scanner can record stage-level timing data.

Example:

```bash
paper-indexer scan data/biorxiv \
  --dry-run \
  --model llama3.1:latest \
  --max-words 1000 \
  --profile \
  --profile-out data/benchmarks/llama31_1000w.csv
```

This writes:

```text
data/benchmarks/llama31_1000w.csv
data/benchmarks/llama31_1000w.json
```

The benchmark records time spent in stages such as:

* hashing the PDF
* extracting PDF text
* local LLM metadata extraction
* filename generation
* database lookup or insert
* file copy or rename, when enabled

In most local runs, the LLM metadata extraction step is expected to dominate wall-clock time.

## Model and prompt-size speed comparison

The script below benchmarks multiple local models and multiple word limits:

```bash
scripts/run_speed_matrix.sh data/biorxiv data/benchmarks/speed_matrix
```

By default, it compares:

```text
llama3.1:latest at 500 words
llama3.1:latest at 1000 words
mistral:latest at 500 words
mistral:latest at 1000 words
```

It writes:

```text
data/benchmarks/speed_matrix/
├── llama3-1-latest_500w.csv
├── llama3-1-latest_500w.json
├── llama3-1-latest_1000w.csv
├── llama3-1-latest_1000w.json
├── mistral-latest_500w.csv
├── mistral-latest_500w.json
├── mistral-latest_1000w.csv
├── mistral-latest_1000w.json
├── summary.csv
└── summary.json
```

## Example local benchmark result

This benchmark was run on a local MacBook Air with Ollama using 9 PDFs in `data/biorxiv`.

| Model             | Words | Total s |  LLM s | Extract s | Other s | s/PDF | PDFs | LLM OK | Relative | Peak RSS MB |
| ----------------- | ----: | ------: | -----: | --------: | ------: | ----: | ---: | -----: | -------: | ----------: |
| `llama3.1:latest` |  1000 |  190.98 | 190.09 |      0.75 |    0.14 | 21.22 |    9 |      9 |    1.00x |         163 |
| `llama3.1:latest` |   500 |  195.80 | 194.91 |      0.75 |    0.14 | 21.76 |    9 |      9 |    1.03x |         154 |
| `mistral:latest`  |  1000 |  208.98 | 208.08 |      0.76 |    0.14 | 23.22 |    9 |      9 |    1.09x |         127 |
| `mistral:latest`  |   500 |  231.57 | 230.69 |      0.75 |    0.13 | 25.73 |    9 |      9 |    1.21x |         139 |

In this run, `llama3.1:latest` with `--max-words 1000` was fastest.

The result also shows an important lesson: shorter prompts are not always faster in a full local pipeline. Runtime can vary because of model loading, caching, thermal throttling, and local machine conditions.

## Quality caveat

Speed is not the only thing that matters.

In one benchmark run, `mistral:latest` sometimes returned incorrect titles such as `PdfMetadata`, despite producing valid JSON. This is useful behaviour for the project to expose: structured output validation checks shape, but it does not guarantee semantic correctness.

For real use, inspect outputs and prefer dry-run or copy mode before renaming originals.

## Git hygiene

The repository should commit:

* source code
* tests
* example TOML files
* downloader scripts
* documentation
* optional benchmark figures

The repository should not commit:

* downloaded PDFs
* SQLite databases
* local benchmark CSV files
* local benchmark JSON files
* virtual environments
* cache folders

These are ignored in `.gitignore`.

## Example public workflow

```bash
git clone <repo-url>
cd local-llm-paper-indexer

python -m venv .venv
source .venv/bin/activate

pip install -e ".[dev,benchmark]"

python scripts/download_biorxiv_test_set.py

paper-indexer scan data/biorxiv \
  --dry-run \
  --model llama3.1:latest \
  --max-words 1000

paper-indexer scan data/biorxiv \
  --apply \
  --copy \
  --model llama3.1:latest \
  --max-words 1000

sqlite3 paper_index.sqlite "SELECT year, title, new_filename FROM pdf_metadata;"
```

## Project status

This is an educational example project. It is designed to show a sensible pattern for combining deterministic Python code with local LLM inference.

The current version is a working MVP.
