"""ots-industry-agent — parse APQC industry PCFs into process baselines.

  uv run ots-industry-agent list
  uv run ots-industry-agent check
  uv run ots-industry-agent sync --all
  uv run ots-industry-agent sync --industry retail --force
  uv run ots-industry-agent sync --industry education --llm-refine
  uv run ots-industry-agent sync-seeds
  uv run ots-industry-agent check-seeds

Designed to run periodically (cron / CI) so baselines track evolving standards:
`check` exits non-zero when any industry is new/changed, so a scheduler can
trigger a `sync` (and open a review PR for the agent-drafted mappings).
"""

from __future__ import annotations

import json

import typer

from .agent import INDUSTRIES_DIR, check as run_check, discover, sync_all, sync_industry
from .refine import llm_credentials_available
from .seeds import check_seeds as run_check_seeds
from .seeds import sync_seeds as run_sync_seeds

app = typer.Typer(help="OTS industry-standards agent", no_args_is_help=True)


@app.command("list")
def list_industries() -> None:
    """List the industry PCF PDFs the agent recognises."""
    for pdf, slug, label in discover(INDUSTRIES_DIR):
        typer.echo(f"{slug:28} {label:32} {pdf.name}")


@app.command()
def check() -> None:
    """Report drift vs the emitted baselines (no writes). Non-zero on drift."""
    report = run_check()
    typer.echo(json.dumps(report, indent=2))
    drifted = [r for r in report if r["status"] in ("new", "changed", "missing-output")]
    if drifted:
        typer.echo(
            f"\n{len(drifted)} industr(y/ies) need sync: "
            + ", ".join(r["slug"] for r in drifted),
            err=True,
        )
        raise typer.Exit(1)
    typer.echo("\nAll industries current.")


@app.command()
def sync(
    industry: str = typer.Option(None, help="single industry slug; omit for all"),
    all: bool = typer.Option(False, "--all", help="sync every discovered industry"),
    force: bool = typer.Option(False, help="re-emit even if the PDF is unchanged"),
    llm_refine: bool = typer.Option(
        False,
        "--llm-refine",
        help="optional LLM pass over AGENT-GENERATED DRAFT mappings",
    ),
) -> None:
    """Parse + emit baselines for changed (or all) industries."""
    if llm_refine and not llm_credentials_available():
        typer.echo(
            "--llm-refine requires OPENROUTER_API_KEY or ANTHROPIC_API_KEY",
            err=True,
        )
        raise typer.Exit(1)

    if industry:
        match = [t for t in discover(INDUSTRIES_DIR) if t[1] == industry]
        if not match:
            typer.echo(f"Unknown industry: {industry}", err=True)
            raise typer.Exit(1)
        pdf, slug, label = match[0]
        results = [
            sync_industry(pdf, slug, label, force=force, llm_refine=llm_refine)
        ]
    else:
        if not all:
            typer.echo("Pass --industry <slug> or --all.", err=True)
            raise typer.Exit(1)
        results = sync_all(force=force, llm_refine=llm_refine)

    failed = False
    for result in results:
        tasks = sum(result.stream_tasks.values())
        typer.echo(
            f"{result.slug:28} {result.status:10} elements={result.element_count:5} "
            f"subtrees={tasks:3} problems={len(result.problems)}"
        )
        for problem in result.problems:
            typer.echo(f"    - {problem}")
            failed = True
    if failed:
        raise typer.Exit(1)


@app.command("sync-seeds")
def sync_seeds_cmd(
    force: bool = typer.Option(
        False, "--force", help="rewrite even when source hashes match"
    ),
) -> None:
    """Refresh Schema.org / Dublin Core SKOS thesauri from published dumps."""
    try:
        result = run_sync_seeds(force=force)
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"sync-seeds failed: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(json.dumps(result, indent=2))


@app.command("check-seeds")
def check_seeds_cmd() -> None:
    """Compare remote Schema.org/DCMI dumps to last sync manifest. Exit 1 on drift."""
    try:
        report = run_check_seeds()
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"check-seeds failed: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(json.dumps(report, indent=2))
    drifted = [
        row
        for row in report
        if row.get("status") in ("new", "changed", "missing-output", "error")
    ]
    if drifted:
        raise typer.Exit(1)
    typer.echo("\nSeed vocabularies current.")


if __name__ == "__main__":
    app()
