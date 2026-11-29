"""Command-line interface for Puzzle Publishing Studio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from puzzle_publishing_studio import __version__
from puzzle_publishing_studio.core.exceptions import GenerationError
from puzzle_publishing_studio.publishing.book_spec import default_book_spec
from puzzle_publishing_studio.publishing.pdf_builder import build_book_pdf
from puzzle_publishing_studio.publishing.preview import render_preview_pages
from puzzle_publishing_studio.publishing.qa import run_pdf_qa, write_qa_report
from puzzle_publishing_studio.sudoku.batch import BatchConfig, generate_batch
from puzzle_publishing_studio.sudoku.export import export_batch_to_json
from puzzle_publishing_studio.sudoku.stress import run_stress_test, write_stress_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pps-sudoku",
        description=(
            "Puzzle Publishing Studio — Sudoku generation and print-ready "
            "PDF interiors (Phase 2)."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Generate a JSON batch of easy puzzles")
    gen.add_argument("--quantity", "-n", type=int, default=10)
    gen.add_argument("--seed", "-s", type=int, default=None)
    gen.add_argument("--target-clues", type=int, default=36)
    gen.add_argument("--min-clues", type=int, default=30)
    gen.add_argument("--max-clues", type=int, default=45)
    gen.add_argument("--max-attempts", type=int, default=None)
    gen.add_argument(
        "--fingerprint-db",
        type=Path,
        default=Path("output/puzzle_fingerprints.sqlite3"),
    )
    gen.add_argument("--book-id", type=str, default=None)
    gen.add_argument(
        "--no-persist",
        action="store_true",
        help="Do not read/write the persistent fingerprint database",
    )
    gen.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("output/sudoku_batch.json"),
    )

    stress = sub.add_parser(
        "stress-test",
        help="Generate and independently validate many easy puzzles",
    )
    stress.add_argument("--quantity", "-n", type=int, default=1000)
    stress.add_argument("--seed", "-s", type=int, default=20261128)
    stress.add_argument("--target-clues", type=int, default=36)
    stress.add_argument("--min-clues", type=int, default=30)
    stress.add_argument("--max-clues", type=int, default=45)
    stress.add_argument(
        "--fingerprint-db",
        type=Path,
        default=Path("output/stress_fingerprints.sqlite3"),
    )
    stress.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("output/stress_test_report.json"),
    )

    book = sub.add_parser("build-book", help="Generate puzzles and a print-ready PDF")
    book.add_argument("--quantity", "-n", type=int, default=100)
    book.add_argument("--seed", "-s", type=int, default=424242)
    book.add_argument("--title", type=str, default=None)
    book.add_argument("--subtitle", type=str, default=None)
    book.add_argument("--publisher", type=str, default=None)
    book.add_argument("--target-clues", type=int, default=36)
    book.add_argument("--min-clues", type=int, default=30)
    book.add_argument("--max-clues", type=int, default=45)
    book.add_argument("--book-id", type=str, default="sudoku-book")
    book.add_argument(
        "--fingerprint-db",
        type=Path,
        default=Path("output/puzzle_fingerprints.sqlite3"),
    )
    book.add_argument("--pdf", type=Path, default=Path("output/sudoku_book.pdf"))
    book.add_argument("--json", type=Path, default=Path("output/sudoku_book.json"))
    book.add_argument("--qa-report", type=Path, default=Path("output/qa_report.json"))
    book.add_argument("--preview-dir", type=Path, default=Path("output/previews"))
    book.add_argument(
        "--from-json",
        type=Path,
        default=None,
        help="Reuse a published inventory JSON instead of generating new puzzles",
    )
    book.add_argument("--copyright-holder", type=str, default=None)
    book.add_argument("--copyright-year", type=int, default=None)
    book.add_argument("--isbn", type=str, default=None)
    book.add_argument(
        "--brand",
        type=str,
        default=None,
        help="Publishing brand on the title page (default: Ponderlane Press)",
    )
    return parser


def _cmd_generate(args: argparse.Namespace) -> int:
    max_attempts = args.max_attempts if args.max_attempts is not None else max(100, args.quantity * 10)
    try:
        config = BatchConfig(
            quantity=args.quantity,
            seed=args.seed,
            target_clues=args.target_clues,
            min_clues=args.min_clues,
            max_clues=args.max_clues,
            max_puzzle_attempts=max_attempts,
            fingerprint_db=args.fingerprint_db,
            book_id=args.book_id,
            persist_fingerprints=not args.no_persist,
            check_persistent_store=not args.no_persist,
        )
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    try:
        batch = generate_batch(config)
    except GenerationError as exc:
        print(f"Generation failed: {exc}", file=sys.stderr)
        return 1

    path = export_batch_to_json(batch, args.output)
    print(
        f"Generated {batch.count} easy Sudoku puzzle(s) "
        f"(seed={batch.seed_used}, attempts={batch.attempts}, "
        f"dup_rejections={batch.stats.duplicate_rejections}, "
        f"failed={batch.stats.failed_attempts}, "
        f"seconds={batch.stats.generation_seconds:.3f})"
    )
    print(f"Clue distribution: {batch.stats.clue_distribution}")
    print(f"Wrote {path}")
    return 0


def _cmd_stress(args: argparse.Namespace) -> int:
    try:
        report = run_stress_test(
            quantity=args.quantity,
            seed=args.seed,
            target_clues=args.target_clues,
            min_clues=args.min_clues,
            max_clues=args.max_clues,
            fingerprint_db=args.fingerprint_db,
        )
    except GenerationError as exc:
        print(f"Stress test generation failed: {exc}", file=sys.stderr)
        return 1

    path = write_stress_report(report, args.output)
    print(json.dumps(report.as_dict(), indent=2))
    print(f"Wrote {path}")
    return 0 if report.passed else 1


def _cmd_build_book(args: argparse.Namespace) -> int:
    overrides: dict = {
        "puzzle_count": args.quantity,
        "seed": args.seed,
        "target_clues": args.target_clues,
        "min_clues": args.min_clues,
        "max_clues": args.max_clues,
        "book_id": args.book_id,
    }
    if args.title:
        overrides["title"] = args.title
    if args.subtitle:
        overrides["subtitle_template"] = args.subtitle
    if args.publisher:
        overrides["publisher"] = args.publisher
    if args.copyright_holder:
        overrides["copyright_holder"] = args.copyright_holder
    if args.copyright_year:
        overrides["copyright_year"] = args.copyright_year
    if args.isbn:
        overrides["isbn"] = args.isbn
    if args.brand:
        overrides["brand"] = args.brand

    try:
        spec = default_book_spec(**overrides)
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    try:
        pdf_path, batch = build_book_pdf(
            args.pdf,
            spec=spec,
            fingerprint_db=args.fingerprint_db,
            from_inventory=args.from_json,
        )
    except GenerationError as exc:
        print(f"Book build failed: {exc}", file=sys.stderr)
        return 1

    # Do not overwrite published inventory when rendering from it
    if args.from_json is None:
        export_batch_to_json(batch, args.json)
    elif Path(args.json) != Path(args.from_json):
        export_batch_to_json(batch, args.json)
    qa = run_pdf_qa(pdf_path, spec=spec, batch=batch)
    write_qa_report(qa, args.qa_report)

    first_puzzle_page = spec.front_matter_pages + 1
    first_solution_page = spec.front_matter_pages + spec.puzzle_pages + 1
    previews = render_preview_pages(
        pdf_path,
        args.preview_dir,
        pages=[1, first_puzzle_page, first_solution_page],
        prefix=args.book_id,
    )

    print(f"PDF: {pdf_path}")
    print(f"JSON: {Path(args.json).resolve()}")
    print(f"QA: {Path(args.qa_report).resolve()} passed={qa.passed}")
    for issue in qa.issues:
        print(f"  QA issue: {issue}")
    for preview in previews:
        print(f"Preview: {preview}")
    return 0 if qa.passed else 1


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    # Back-compat: `pps-sudoku -n 10` => generate
    if raw and raw[0] not in {"generate", "stress-test", "build-book", "-h", "--help", "--version"}:
        if raw[0].startswith("-"):
            raw = ["generate", *raw]
    parser = build_parser()
    args = parser.parse_args(raw)

    if args.command == "generate":
        return _cmd_generate(args)
    if args.command == "stress-test":
        return _cmd_stress(args)
    if args.command == "build-book":
        return _cmd_build_book(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
