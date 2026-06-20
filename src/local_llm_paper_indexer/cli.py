from __future__ import annotations

import shutil
from pathlib import Path

import typer
from rich.console import Console

from local_llm_paper_indexer.database import (
    init_db,
    insert_pdf_metadata,
    is_known_pdf,
    sha256_file,
)
from local_llm_paper_indexer.filenames import make_pdf_filename, unique_path
from local_llm_paper_indexer.llm_client import infer_metadata_with_ollama
from local_llm_paper_indexer.pdf_text import extract_pdf_text
from local_llm_paper_indexer.profiling import RunProfiler

app = typer.Typer(
    help="Index and safely rename PDFs using a local LLM.",
    no_args_is_help=True,
)

console = Console()


@app.callback()
def main() -> None:
    """
    Index and safely rename PDFs using deterministic PDF extraction plus a local LLM.
    """


@app.command()
def scan(
    folder: Path = typer.Argument(
        ...,
        help="Folder containing PDF files.",
    ),
    db: Path = typer.Option(
        Path("paper_index.sqlite"),
        "--db",
        help="SQLite database path.",
    ),
    model: str = typer.Option(
        "llama3.1:latest",
        "--model",
        help="Ollama model name.",
    ),
    base_url: str = typer.Option(
        "http://localhost:11434",
        "--base-url",
        help="Ollama base URL.",
    ),
    recursive: bool = typer.Option(
        False,
        "--recursive",
        help="Scan subfolders recursively.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Preview suggested filenames without updating files or database.",
    ),
    apply_changes: bool = typer.Option(
        False,
        "--apply",
        help="Actually update the database and copy or rename files.",
    ),
    copy_files: bool = typer.Option(
        False,
        "--copy",
        help="Copy files instead of renaming originals. Only used with --apply.",
    ),
    min_confidence: float = typer.Option(
        0.8,
        "--min-confidence",
        help="Minimum LLM confidence required for automatic copy/rename.",
    ),
    max_words: int = typer.Option(
        1000,
        "--max-words",
        help="Maximum number of extracted PDF words sent to the LLM.",
    ),
    profile: bool = typer.Option(
        False,
        "--profile",
        help="Record stage-level timing data for benchmarking.",
    ),
    profile_out: Path = typer.Option(
        Path("data/benchmarks/scan_profile.csv"),
        "--profile-out",
        help="Output CSV path for benchmark profile data.",
    ),
) -> None:
    """
    Scan a folder of PDFs, infer metadata, suggest filenames, and optionally copy/rename them.
    """

    if not folder.exists():
        console.print(f"[red]Folder does not exist:[/red] {folder}")
        raise typer.Exit(code=1)

    if not folder.is_dir():
        console.print(f"[red]Path is not a folder:[/red] {folder}")
        raise typer.Exit(code=1)

    if dry_run and apply_changes:
        console.print("[red]Use either --dry-run or --apply, not both.[/red]")
        raise typer.Exit(code=1)

    if max_words < 1:
        console.print("[red]--max-words must be at least 1.[/red]")
        raise typer.Exit(code=1)

    # If --apply is not provided, behave as a dry run.
    effective_dry_run = dry_run or not apply_changes

    profiler = RunProfiler(
        enabled=profile,
        run_info={
            "folder": str(folder),
            "db": str(db),
            "model": model,
            "base_url": base_url,
            "recursive": recursive,
            "dry_run": effective_dry_run,
            "apply": apply_changes,
            "copy": copy_files,
            "min_confidence": min_confidence,
            "max_words": max_words,
        },
    )

    if effective_dry_run:
        console.print("[cyan]Running in dry-run mode. No files or database entries will be changed.[/cyan]")
    else:
        init_db(db)
        console.print(f"[green]Database:[/green] {db}")

    pattern = "**/*.pdf" if recursive else "*.pdf"
    pdfs = sorted(folder.glob(pattern))

    if not pdfs:
        console.print("[yellow]No PDFs found.[/yellow]")

        if profile:
            profiler.write_csv(profile_out)
            profiler.write_json(profile_out.with_suffix(".json"))
            console.print(f"[green]Benchmark CSV written:[/green] {profile_out}")
            console.print(f"[green]Benchmark JSON written:[/green] {profile_out.with_suffix('.json')}")

        return

    console.print(f"[bold]Found {len(pdfs)} PDF(s).[/bold]")
    console.print(f"[bold]Model:[/bold] {model}")
    console.print(f"[bold]Max words sent to LLM:[/bold] {max_words}")

    for pdf_path in pdfs:
        console.rule(f"[bold]{pdf_path.name}[/bold]")

        try:
            with profiler.stage(pdf_path.name, "hash_pdf"):
                digest = sha256_file(pdf_path)
        except Exception as exc:
            console.print(f"[red]Could not hash file:[/red] {exc}")
            continue

        if not effective_dry_run:
            try:
                with profiler.stage(pdf_path.name, "database_lookup"):
                    known_pdf = is_known_pdf(db, digest)
            except Exception as exc:
                console.print(f"[red]Could not query database:[/red] {exc}")
                continue

            if known_pdf:
                console.print("[dim]Already in database; skipping.[/dim]")
                continue

        try:
            with profiler.stage(pdf_path.name, "extract_pdf_text"):
                text = extract_pdf_text(pdf_path)
        except Exception as exc:
            console.print(f"[red]Could not extract PDF text:[/red] {exc}")
            continue

        if len(text) < 200:
            console.print("[yellow]Not enough text extracted; skipping.[/yellow]")
            console.print("[dim]This may be a scanned PDF or image-only document.[/dim]")
            continue

        try:
            with profiler.stage(pdf_path.name, "llm_metadata"):
                metadata = infer_metadata_with_ollama(
                    text,
                    base_url=base_url,
                    model=model,
                    max_words=max_words,
                )
        except Exception as exc:
            console.print(f"[red]LLM metadata extraction failed:[/red] {exc}")
            continue

        try:
            with profiler.stage(pdf_path.name, "make_filename"):
                suggested_name = make_pdf_filename(metadata.year, metadata.filename_slug)
                suggested_path = unique_path(pdf_path.with_name(suggested_name))
        except Exception as exc:
            console.print(f"[red]Could not generate suggested filename:[/red] {exc}")
            continue

        should_write_file = (
            metadata.confidence >= min_confidence
            and not metadata.review_needed
        )

        console.print(f"[bold]Title:[/bold] {metadata.title}")
        console.print(f"[bold]Year:[/bold] {metadata.year}")
        console.print(f"[bold]Confidence:[/bold] {metadata.confidence}")
        console.print(f"[bold]Review needed:[/bold] {metadata.review_needed}")
        console.print(f"[bold]Suggested filename:[/bold] {suggested_path.name}")

        if effective_dry_run:
            console.print("[cyan]Dry run only; no file or database changes made.[/cyan]")
            continue

        new_path: Path | None = None

        if should_write_file:
            try:
                with profiler.stage(pdf_path.name, "write_file"):
                    if copy_files:
                        shutil.copy2(pdf_path, suggested_path)
                        console.print(f"[green]Copied to:[/green] {suggested_path}")
                    else:
                        pdf_path.rename(suggested_path)
                        console.print(f"[green]Renamed to:[/green] {suggested_path}")

                new_path = suggested_path

            except Exception as exc:
                console.print(f"[red]Could not write file:[/red] {exc}")
                continue
        else:
            console.print(
                "[yellow]Low confidence or review needed; file was not copied/renamed.[/yellow]"
            )

        try:
            with profiler.stage(pdf_path.name, "database_insert"):
                insert_pdf_metadata(
                    db,
                    sha256=digest,
                    original_path=pdf_path,
                    new_path=new_path,
                    metadata=metadata,
                )
        except Exception as exc:
            console.print(f"[red]Could not update database:[/red] {exc}")
            continue

        console.print("[green]Database updated.[/green]")

    if profile:
        profiler.write_csv(profile_out)
        profiler.write_json(profile_out.with_suffix(".json"))
        console.print(f"[green]Benchmark CSV written:[/green] {profile_out}")
        console.print(f"[green]Benchmark JSON written:[/green] {profile_out.with_suffix('.json')}")
