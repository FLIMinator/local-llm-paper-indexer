from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path
from urllib.request import Request, urlopen


def download_file(url: str, out_path: Path, overwrite: bool = False) -> None:
    if out_path.exists() and not overwrite:
        print(f"Already exists, skipping: {out_path}")
        return

    print(f"Downloading: {url}")
    request = Request(
        url,
        headers={
            "User-Agent": "local-llm-paper-indexer/0.1"
        },
    )

    with urlopen(request, timeout=60) as response:
        content_type = response.headers.get("Content-Type", "")
        data = response.read()

    if b"%PDF" not in data[:1024]:
        raise RuntimeError(
            f"Downloaded file does not look like a PDF: {url} "
            f"(Content-Type: {content_type})"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    print(f"Saved: {out_path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "config",
        type=Path,
        default=Path("examples/biorxiv_test_set.toml"),
        nargs="?",
        help="Path to bioRxiv test set TOML.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/biorxiv"),
        help="Output folder for downloaded PDFs.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing PDFs.",
    )

    args = parser.parse_args()

    with args.config.open("rb") as handle:
        config = tomllib.load(handle)

    papers = config.get("papers", [])

    if not papers:
        print(f"No papers found in {args.config}")
        return 1

    for paper in papers:
        name = paper["name"]
        url = paper["pdf_url"]
        out_path = args.out / f"{name}.pdf"

        try:
            download_file(url, out_path, overwrite=args.overwrite)
        except Exception as exc:
            print(f"Failed: {name}: {exc}", file=sys.stderr)
            return 1

    print(f"\nDownloaded {len(papers)} PDF(s) to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
