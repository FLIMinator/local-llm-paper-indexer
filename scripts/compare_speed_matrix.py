from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from rich.console import Console
from rich.table import Table


console = Console()


@dataclass
class BenchmarkSummary:
    model: str
    max_words: int
    profile_csv: str
    profile_json: str
    pdf_count: int
    llm_pdf_count: int
    total_wall_seconds: float
    llm_wall_seconds: float
    extract_wall_seconds: float
    other_wall_seconds: float
    mean_seconds_per_pdf: float
    peak_rss_mb: float | None


def safe_slug(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text or "model"


def run_paper_indexer(
    *,
    folder: Path,
    model: str,
    max_words: int,
    profile_csv: Path,
    base_url: str,
    recursive: bool,
) -> None:
    cmd = [
        "paper-indexer",
        "scan",
        str(folder),
        "--dry-run",
        "--model",
        model,
        "--base-url",
        base_url,
        "--max-words",
        str(max_words),
        "--profile",
        "--profile-out",
        str(profile_csv),
    ]

    if recursive:
        cmd.append("--recursive")

    console.rule(f"[bold]Model: {model} | max_words: {max_words}[/bold]")
    console.print("[dim]" + " ".join(cmd) + "[/dim]")

    result = subprocess.run(cmd)

    if result.returncode != 0:
        raise RuntimeError(
            f"paper-indexer failed for model={model!r}, max_words={max_words}"
        )

    if not profile_csv.exists():
        raise RuntimeError(f"Expected profile CSV was not created: {profile_csv}")

    profile_json = profile_csv.with_suffix(".json")
    if not profile_json.exists():
        raise RuntimeError(f"Expected profile JSON was not created: {profile_json}")


def summarize_profile(
    *,
    model: str,
    max_words: int,
    profile_csv: Path,
) -> BenchmarkSummary:
    profile_json = profile_csv.with_suffix(".json")

    data = json.loads(profile_json.read_text(encoding="utf-8"))
    records = data.get("records", [])

    if not records:
        raise RuntimeError(f"No profile records found in {profile_json}")

    stage_totals: dict[str, float] = defaultdict(float)
    pdf_totals: dict[str, float] = defaultdict(float)
    llm_pdfs: set[str] = set()
    rss_values: list[float] = []

    for record in records:
        pdf_name = record["pdf_name"]
        stage = record["stage"]
        wall_seconds = float(record["wall_seconds"])

        stage_totals[stage] += wall_seconds
        pdf_totals[pdf_name] += wall_seconds

        if stage == "llm_metadata":
            llm_pdfs.add(pdf_name)

        for key in ("rss_mb_start", "rss_mb_end"):
            value = record.get(key)
            if value is not None:
                try:
                    rss_values.append(float(value))
                except (TypeError, ValueError):
                    pass

    total = sum(stage_totals.values())
    llm = stage_totals.get("llm_metadata", 0.0)
    extract = stage_totals.get("extract_pdf_text", 0.0)
    other = total - llm - extract
    pdf_count = len(pdf_totals)

    return BenchmarkSummary(
        model=model,
        max_words=max_words,
        profile_csv=str(profile_csv),
        profile_json=str(profile_json),
        pdf_count=pdf_count,
        llm_pdf_count=len(llm_pdfs),
        total_wall_seconds=total,
        llm_wall_seconds=llm,
        extract_wall_seconds=extract,
        other_wall_seconds=other,
        mean_seconds_per_pdf=total / pdf_count if pdf_count else 0.0,
        peak_rss_mb=max(rss_values) if rss_values else None,
    )


def write_summary_csv(summaries: list[BenchmarkSummary], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = [asdict(summary) for summary in summaries]

    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_summary_json(summaries: list[BenchmarkSummary], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [asdict(summary) for summary in summaries]
    out_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")


def print_summary_table(summaries: list[BenchmarkSummary]) -> None:
    summaries = sorted(summaries, key=lambda row: row.total_wall_seconds)
    fastest = summaries[0].total_wall_seconds

    table = Table(title="Local LLM speed matrix")
    table.add_column("Model")
    table.add_column("Words", justify="right")
    table.add_column("Total s", justify="right")
    table.add_column("LLM s", justify="right")
    table.add_column("Extract s", justify="right")
    table.add_column("Other s", justify="right")
    table.add_column("s/PDF", justify="right")
    table.add_column("PDFs", justify="right")
    table.add_column("LLM OK", justify="right")
    table.add_column("Relative", justify="right")
    table.add_column("Peak RSS MB", justify="right")

    for summary in summaries:
        relative = summary.total_wall_seconds / fastest if fastest else 1.0

        table.add_row(
            summary.model,
            str(summary.max_words),
            f"{summary.total_wall_seconds:.2f}",
            f"{summary.llm_wall_seconds:.2f}",
            f"{summary.extract_wall_seconds:.2f}",
            f"{summary.other_wall_seconds:.2f}",
            f"{summary.mean_seconds_per_pdf:.2f}",
            str(summary.pdf_count),
            str(summary.llm_pdf_count),
            f"{relative:.2f}x",
            f"{summary.peak_rss_mb:.0f}" if summary.peak_rss_mb is not None else "n/a",
        )

    console.print(table)

    winner = summaries[0]
    console.print(
        f"\n[green]Fastest:[/green] {winner.model} at {winner.max_words} words "
        f"({winner.total_wall_seconds:.2f} seconds)"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Benchmark paper-indexer across multiple Ollama models and word limits."
    )
    parser.add_argument(
        "folder",
        type=Path,
        help="Folder containing PDFs, for example data/biorxiv.",
    )
    parser.add_argument(
        "--models",
        nargs="+",
        default=["llama3.1:latest", "mistral:latest"],
        help="Ollama models to benchmark.",
    )
    parser.add_argument(
        "--word-limits",
        nargs="+",
        type=int,
        default=[500, 1000],
        help="Word limits to test.",
    )
    parser.add_argument(
        "--base-url",
        default="http://localhost:11434",
        help="Ollama base URL.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/benchmarks/speed_matrix"),
        help="Output folder for benchmark profiles and summaries.",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Scan PDFs recursively.",
    )
    parser.add_argument(
        "--skip-run",
        action="store_true",
        help="Skip running paper-indexer and only summarize existing profiles.",
    )

    args = parser.parse_args()

    if not args.folder.exists():
        console.print(f"[red]Folder does not exist:[/red] {args.folder}")
        return 1

    if not args.folder.is_dir():
        console.print(f"[red]Path is not a folder:[/red] {args.folder}")
        return 1

    args.out.mkdir(parents=True, exist_ok=True)

    summaries: list[BenchmarkSummary] = []

    for model in args.models:
        model_slug = safe_slug(model)

        for max_words in args.word_limits:
            profile_csv = args.out / f"{model_slug}_{max_words}w.csv"

            if not args.skip_run:
                run_paper_indexer(
                    folder=args.folder,
                    model=model,
                    max_words=max_words,
                    profile_csv=profile_csv,
                    base_url=args.base_url,
                    recursive=args.recursive,
                )
            else:
                if not profile_csv.exists():
                    raise RuntimeError(f"Missing profile CSV: {profile_csv}")
                if not profile_csv.with_suffix(".json").exists():
                    raise RuntimeError(f"Missing profile JSON: {profile_csv.with_suffix('.json')}")

            summaries.append(
                summarize_profile(
                    model=model,
                    max_words=max_words,
                    profile_csv=profile_csv,
                )
            )

    summaries = sorted(summaries, key=lambda row: row.total_wall_seconds)

    summary_csv = args.out / "summary.csv"
    summary_json = args.out / "summary.json"

    write_summary_csv(summaries, summary_csv)
    write_summary_json(summaries, summary_json)
    print_summary_table(summaries)

    console.print(f"\n[green]Wrote summary CSV:[/green] {summary_csv}")
    console.print(f"[green]Wrote summary JSON:[/green] {summary_json}")
    console.print(f"[green]Raw profiles:[/green] {args.out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
