from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt


def read_profile(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def plot_stage_totals(rows: list[dict[str, str]], out_path: Path) -> None:
    totals: dict[str, float] = defaultdict(float)

    for row in rows:
        stage = row["stage"]
        totals[stage] += float(row["wall_seconds"])

    stages = list(totals.keys())
    values = [totals[stage] for stage in stages]

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(stages, values)
    ax.set_title("Total wall-clock time by pipeline stage")
    ax.set_xlabel("Stage")
    ax.set_ylabel("Wall-clock time (seconds)")
    ax.tick_params(axis="x", rotation=45)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def plot_pdf_totals(rows: list[dict[str, str]], out_path: Path) -> None:
    totals: dict[str, float] = defaultdict(float)

    for row in rows:
        pdf_name = row["pdf_name"]
        totals[pdf_name] += float(row["wall_seconds"])

    pdfs = list(totals.keys())
    values = [totals[pdf] for pdf in pdfs]

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar(pdfs, values)
    ax.set_title("Total wall-clock time per PDF")
    ax.set_xlabel("PDF")
    ax.set_ylabel("Wall-clock time (seconds)")
    ax.tick_params(axis="x", rotation=45)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("profile_csv", type=Path)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("docs/images"),
        help="Output folder for benchmark figures.",
    )

    args = parser.parse_args()
    rows = read_profile(args.profile_csv)

    if not rows:
        print(f"No rows found in {args.profile_csv}")
        return 1

    plot_stage_totals(rows, args.out / "benchmark_stage_totals.jpg")
    plot_pdf_totals(rows, args.out / "benchmark_pdf_totals.jpg")

    print(f"Wrote: {args.out / 'benchmark_stage_totals.jpg'}")
    print(f"Wrote: {args.out / 'benchmark_pdf_totals.jpg'}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
