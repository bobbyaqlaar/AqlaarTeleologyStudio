"""ots-templates — validate, project and load template packs.

    uv run ots-templates validate PACK.json [--dep DEP.json ...]
    uv run ots-templates project PACK.json [--dep DEP.json ...] --out OUT.ttl
    uv run ots-templates project --pack PACK_ID --out OUT.ttl        # from Postgres
    uv run ots-templates load PACK.json [--expected-version N]       # into Postgres
    uv run ots-templates import-apqc (--industry SLUG | --all) [--out-dir DIR] [--load [--update]]
    uv run ots-templates verify-baselines (--industry SLUG | --all)
    uv run ots-templates draft-streams --industry telecom

Every failure exits non-zero and prints the issues with their element ids.
DB commands use OTS_DATABASE_URL, like the API.
"""

from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

import typer

from services.templates.pack_file import PackFileError, read_pack
from services.templates.projector import ProjectionError, element_counts, project
from services.templates.validate import validate_pack

app = typer.Typer(add_completion=False, help=__doc__)


@app.callback()
def _telemetry(ctx: typer.Context) -> None:
    """Install tracing once, say where spans go, wrap the command in a root span
    and flush before this short-lived process exits (pillar 3)."""
    from services.templates.tracing import (
        configure_cli_tracing,
        flush,
        template_span,
    )

    typer.echo(configure_cli_tracing(), err=True)
    ctx.call_on_close(flush)  # closes last: after the root span below has ended
    command = ctx.invoked_subcommand or "unknown"
    ctx.with_resource(
        template_span(f"cli.{command}", role="template-cli", command=command)
    )


_API_DIR = Path(__file__).resolve().parents[1] / "api"


def _fail(lines: list[str]) -> None:
    for line in lines:
        typer.echo(line, err=True)
    raise typer.Exit(code=1)


def _read(path: Path):  # noqa: ANN202 — Pack
    try:
        return read_pack(path)
    except (OSError, PackFileError) as exc:
        _fail([f"cannot read {path}: {exc}"])


def _api():  # noqa: ANN202 — module namespace
    """services/api modules use bare imports (see migrations/env.py)."""
    if str(_API_DIR) not in sys.path:
        sys.path.insert(0, str(_API_DIR))
    import audit
    import db
    import template_store

    return audit, db, template_store


def _db_error(exc: Exception) -> str:
    first = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
    return (
        f"database error ({type(exc).__name__}): {first}\n"
        "  Is Postgres reachable at OTS_DATABASE_URL, and is the schema migrated "
        "(start the API once, or run alembic upgrade head in services/api)?"
    )


def _cli_actor(audit):  # noqa: ANN001, ANN202
    return audit.Actor(
        id="cli:ots-templates",
        name="ots-templates CLI",
        role="system",
        function_units=[],
    )


@contextmanager
def _db_session():  # noqa: ANN202 — yields (session, template_store, actor)
    """One home for CLI database access: any SQLAlchemy error exits with a
    one-line cause instead of a traceback."""
    audit, db, template_store = _api()
    from sqlalchemy.exc import SQLAlchemyError
    from sqlmodel import Session

    try:
        with Session(db.engine) as session:
            yield session, template_store, _cli_actor(audit)
    except SQLAlchemyError as exc:
        _fail([_db_error(exc)])


def _save_and_describe(session, template_store, actor, pack, expected_version) -> str:  # noqa: ANN001
    """Save, and report the store's verdict on whether anything was written."""
    result = template_store.save_pack(session, pack, actor, expected_version)
    if not result.written:
        return f"unchanged — identical to stored version {result.version}"
    return f"stored at version {result.version}"


@app.command()
def validate(
    pack_file: Path,
    dep: list[Path] = typer.Option(
        [], "--dep", help="Dependency pack file (repeatable)."
    ),
) -> None:
    """Validate a pack file (no database)."""
    pack = _read(pack_file)
    deps = [_read(p) for p in dep]
    issues = validate_pack(pack, deps)
    if issues:
        _fail(
            [f"{len(issues)} issue(s) in pack '{pack.id}':"]
            + [f"  {i}" for i in issues]
        )
    typer.echo(
        f"pack '{pack.id}' is valid: {len(pack.components)} components, "
        f"{len(pack.attributes)} attributes, {len(pack.edges)} edges, {len(pack.axioms)} axioms"
    )


@app.command("project")
def project_cmd(
    pack_file: Optional[Path] = typer.Argument(
        None, help="Pack file (omit with --pack)."
    ),
    pack_id: Optional[str] = typer.Option(
        None, "--pack", help="Project a stored pack."
    ),
    dep: list[Path] = typer.Option(
        [], "--dep", help="Dependency pack file (repeatable)."
    ),
    out: Path = typer.Option(..., "--out", help="Turtle output path."),
) -> None:
    """Project a pack to Turtle; fails on any validation or SHACL issue."""
    if (pack_file is None) == (pack_id is None):
        _fail(["give exactly one of PACK_FILE or --pack"])
    if pack_file is not None:
        pack = _read(pack_file)
        deps = [_read(p) for p in dep]
    else:
        with _db_session() as (session, template_store, _actor):
            pack, deps = template_store.load_with_dependencies(session, pack_id or "")
        if pack is None:
            _fail([f"no stored pack '{pack_id}'"])
    try:
        graph = project(pack, deps)
    except ProjectionError as exc:
        _fail(
            [f"{len(exc.issues)} issue(s) projecting pack '{pack.id}':"]
            + [f"  {i}" for i in exc.issues]
        )
    graph.bind("otsm", "http://ots.local/meta/")
    graph.bind("c", "http://ots.local/c/")
    out.write_text(graph.serialize(format="turtle"), encoding="utf-8")
    counts = ", ".join(f"{k} {v}" for k, v in element_counts(graph).items())
    typer.echo(
        f"wrote {len(graph)} triples for pack '{pack.id}' (this pack only) to {out}: {counts}"
    )


@app.command()
def load(
    pack_file: Path,
    expected_version: Optional[int] = typer.Option(
        None,
        "--expected-version",
        help="Stored version this save replaces (omit for a new pack).",
    ),
) -> None:
    """Validate and save a pack file into Postgres."""
    pack = _read(pack_file)
    with _db_session() as (session, template_store, actor):
        try:
            outcome = _save_and_describe(
                session, template_store, actor, pack, expected_version
            )
        except template_store.PackInvalid as exc:
            _fail(
                [f"{len(exc.issues)} issue(s); nothing written:"]
                + [f"  {i}" for i in exc.issues]
            )
        except template_store.StalePackVersion as exc:
            _fail([f"not written: {exc}"])
    typer.echo(f"pack '{pack.id}' {outcome}")


def _sources(industry: Optional[str], all_sources: bool):  # noqa: ANN202
    from services.templates.importers.apqc import (
        ImportFailure,
        reference_sources,
        source_for,
    )

    if (industry is None) == (not all_sources):
        _fail(["give exactly one of --industry SLUG or --all"])
    try:
        return [source_for(industry)] if industry else reference_sources()
    except ImportFailure as exc:
        _fail([str(exc)])


@app.command("import-apqc")
def import_apqc(
    industry: Optional[str] = typer.Option(
        None, "--industry", help="Industry slug, e.g. retail."
    ),
    all_sources: bool = typer.Option(
        False, "--all", help="Every APQC reference source."
    ),
    out_dir: Optional[Path] = typer.Option(
        None, "--out-dir", help="Write pack JSON files here."
    ),
    load_db: bool = typer.Option(False, "--load", help="Save the packs into Postgres."),
    update: bool = typer.Option(
        False,
        "--update",
        help="With --load: replace an existing stored pack at its current version.",
    ),
) -> None:
    """Re-parse ReferenceDocs into APQC capability-map packs (no ingest cache)."""
    from services.templates.importers.apqc import ImportFailure, import_source
    from services.templates.pack_file import write_pack

    if not out_dir and not load_db:
        _fail(["nothing to do: give --out-dir and/or --load"])
    if update and not load_db:
        _fail(["--update only applies with --load"])
    failures: list[str] = []
    for source in _sources(industry, all_sources):
        try:
            result = import_source(source)
        except ImportFailure as exc:
            failures.append(f"{source.slug}: {exc}")
            continue
        pack = result.pack
        for warning in result.warnings:
            typer.echo(f"  warning {source.slug}: {warning}", err=True)
        if out_dir:
            out_dir.mkdir(parents=True, exist_ok=True)
            write_pack(pack, out_dir / f"{pack.id}.json")
        stored_note = ""
        if load_db:
            stored_note = _store_imported(pack, update, failures)
            if stored_note is None:
                continue
        typer.echo(
            f"{pack.id} (APQC PCF v{source.pcf_version}, {source.path.name}): "
            f"{len(pack.components)} components, {len(pack.edges)} edges, "
            f"{len(result.warnings)} repair warning(s){stored_note}"
        )
    if failures:
        _fail([f"{len(failures)} source(s) failed:"] + [f"  {f}" for f in failures])


def _store_imported(pack, update: bool, failures: list[str]) -> Optional[str]:  # noqa: ANN001
    with _db_session() as (session, template_store, actor):
        expected = template_store.stored_version(session, pack.id) if update else None
        try:
            outcome = _save_and_describe(session, template_store, actor, pack, expected)
        except (template_store.PackInvalid, template_store.StalePackVersion) as exc:
            failures.append(f"{pack.id}: not stored — {exc}")
            return None
    return f"; {outcome}"


@app.command("verify-baselines")
def verify_baselines(
    industry: Optional[str] = typer.Option(None, "--industry", help="Industry slug."),
    all_sources: bool = typer.Option(
        False, "--all", help="Every APQC reference source."
    ),
    baselines_dir: Optional[Path] = typer.Option(
        None, "--baselines-dir", help="Baselines root (default: data/baselines)."
    ),
) -> None:
    """Re-parse ReferenceDocs and compare each stream scope with data/baselines."""
    from services.templates.importers.apqc import ImportFailure, import_source
    from services.templates.importers.baseline_check import (
        BASELINES_DIR,
        STATUSES,
        compare_pack,
    )

    counts = dict.fromkeys(STATUSES, 0)
    failures: list[str] = []
    for source in _sources(industry, all_sources):
        try:
            result = import_source(source)
        except ImportFailure as exc:
            failures.append(f"{source.slug}: {exc}")
            continue
        for comparison in compare_pack(
            result.pack, source.slug, baselines_dir or BASELINES_DIR
        ):
            counts[comparison.status] += 1
            typer.echo(comparison.line())
    summary = ", ".join(f"{k} {v}" for k, v in counts.items())
    typer.echo(f"compared streams — {summary}; import failures {len(failures)}")
    if failures or counts["diff"] or counts["missing_baseline"]:
        _fail([f"  {f}" for f in failures] or ["baseline mismatch"])


@app.command("draft-streams")
def draft_streams(
    industry: str = typer.Option(
        ..., "--industry", help="Only 'telecom' has no committed APQC mapping."
    ),
) -> None:
    """Draft an APQC stream mapping with the industry agent's heuristics."""
    from services.ingest.industry_agent.agent import (
        AGENT_DRAFT_MARKER,
        _write_streams_yaml,
    )
    from services.ingest.industry_agent.mapping import propose_streams
    from services.templates.importers.apqc import (
        ImportFailure,
        mapping_path,
        parse_source,
        source_for,
    )

    try:
        source = source_for(industry)
        elements = parse_source(source)
    except ImportFailure as exc:
        _fail([str(exc)])
    target = mapping_path(industry)
    proposal = propose_streams(elements)
    if not _write_streams_yaml(industry, source.label, proposal, path=target):
        _fail(
            [
                f"{target} exists without the '{AGENT_DRAFT_MARKER}' marker (curated); not overwritten"
            ]
        )
    total = sum(len(v["subtrees"]) for v in proposal.values())
    empty = [k for k, v in proposal.items() if not v["subtrees"]]
    typer.echo(
        f"wrote draft {target} ({total} subtrees across {len(proposal)} streams"
        + (f"; no match for {empty}" if empty else "")
        + ") — review before publishing"
    )


if __name__ == "__main__":
    app()
