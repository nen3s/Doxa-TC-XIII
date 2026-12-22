"""Import CV files as candidates, applications, and document records."""

import argparse
import csv
import hashlib
import mimetypes
import os
import re
import shutil
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4
from zipfile import BadZipFile

from docx import Document as WordDocument
from docx.opc.exceptions import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import ApplicationStatus, DocumentType
from app.models.tables import Application, Candidate, Document, JobOffer


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


@dataclass(frozen=True)
class CandidateDetails:
    full_name: str
    email: str
    phone: str | None


def _database_url() -> str:
    url = get_settings().database_url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def _load_candidate_csv(folder: Path) -> dict[str, CandidateDetails]:
    csv_path = folder / "candidates.csv"
    if not csv_path.is_file():
        return {}

    candidates: dict[str, CandidateDetails] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required_columns = {"filename", "full_name", "email", "phone"}
        if not reader.fieldnames or not required_columns.issubset(reader.fieldnames):
            raise SystemExit(
                "candidates.csv must contain filename,full_name,email,phone columns."
            )

        for line_number, row in enumerate(reader, start=2):
            filename = (row.get("filename") or "").strip()
            full_name = (row.get("full_name") or "").strip()
            email = (row.get("email") or "").strip().lower()
            phone = (row.get("phone") or "").strip() or None
            if not filename or not full_name or not email:
                raise SystemExit(
                    f"candidates.csv line {line_number} requires filename, full_name, and email."
                )
            if len(full_name) > 255 or len(email) > 320 or (phone and len(phone) > 50):
                raise SystemExit(
                    f"candidates.csv line {line_number} exceeds a database field limit."
                )

            key = Path(filename).name.casefold()
            if key in candidates:
                raise SystemExit(
                    f"candidates.csv contains multiple rows for {Path(filename).name}."
                )
            candidates[key] = CandidateDetails(full_name, email, phone)
    return candidates


def _fallback_candidate(filename: str) -> CandidateDetails:
    stem = Path(filename).stem
    display_stem = re.sub(r"(?i)^cv[\s_-]+", "", stem)
    words = re.findall(r"[^\W_]+", display_stem, flags=re.UNICODE)
    full_name = " ".join(word.capitalize() for word in words) or "Unknown Candidate"
    ascii_stem = unicodedata.normalize("NFKD", display_stem).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_stem.lower()).strip("_")
    if not slug:
        slug = f"candidate_{hashlib.sha256(filename.encode('utf-8')).hexdigest()[:16]}"
    if len(slug) > 300:
        suffix = hashlib.sha256(filename.encode("utf-8")).hexdigest()[:16]
        slug = f"{slug[:280]}_{suffix}"
    if len(full_name) > 255:
        raise SystemExit(f"Filename is too long to derive a candidate name: {filename}")
    return CandidateDetails(full_name, f"{slug}@import.local", None)


def _extract_text(path: Path) -> tuple[str, bool]:
    extension = path.suffix.lower()
    if extension == ".pdf":
        reader = PdfReader(str(path))
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
        return text, not text
    if extension == ".docx":
        document = WordDocument(str(path))
        parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text]
        for table in document.tables:
            for row in table.rows:
                parts.append("\t".join(cell.text for cell in row.cells))
        return "\n".join(parts).strip(), False
    if extension == ".txt":
        return path.read_text(encoding="utf-8-sig").strip(), False
    raise ValueError(f"Unsupported CV format: {extension}")


def _storage_directory(storage_dir: str) -> Path:
    destination = Path(storage_dir).expanduser() / "cvs"
    try:
        destination.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SystemExit(
            f"Cannot create CV storage directory {destination}; set STORAGE_DIR to a writable path."
        ) from exc
    if not destination.is_dir() or not os.access(destination, os.W_OK):
        raise SystemExit(
            f"CV storage directory {destination} is not writable; set STORAGE_DIR to a writable path."
        )
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offer-id", type=UUID, required=True)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument(
        "--status",
        choices=[status.value for status in ApplicationStatus],
        default=ApplicationStatus.RECEIVED.value,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="read and plan the import without copying files or committing database changes",
    )
    args = parser.parse_args()

    folder = args.folder.expanduser().resolve()
    if not folder.is_dir():
        raise SystemExit(f"CV folder does not exist or is not a directory: {folder}")

    settings = get_settings()
    engine = create_engine(_database_url())
    copied_files: list[Path] = []
    committed = False
    imported = 0
    would_import = 0
    skipped = 0
    warnings: list[str] = []
    application_ids: dict[str, None] = {}

    try:
        with Session(engine, autoflush=False) as session:
            if session.get(JobOffer, args.offer_id) is None:
                raise SystemExit(
                    f"Job offer {args.offer_id} does not exist. Create or select an existing "
                    "offer first; this script never creates offers."
                )

            csv_candidates = _load_candidate_csv(folder)
            input_files = sorted(
                (
                    path
                    for path in folder.iterdir()
                    if path.is_file()
                    and path.name.casefold() != "candidates.csv"
                ),
                key=lambda path: path.name.casefold(),
            )
            storage = None if args.dry_run else _storage_directory(settings.storage_dir)
            candidate_cache: dict[str, tuple[Candidate, bool]] = {}
            application_cache: dict[UUID, UUID | None] = {}
            added_candidate_ids: set[UUID] = set()

            for source in input_files:
                if source.is_symlink():
                    print(f"Skipped symlink: {source.name}")
                    skipped += 1
                    continue
                if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    print(f"Skipped unsupported file: {source.name}")
                    skipped += 1
                    continue
                if len(source.name) > 255:
                    raise SystemExit(f"Filename exceeds the database limit: {source.name}")

                details = csv_candidates.get(source.name.casefold())
                if details is None:
                    details = _fallback_candidate(source.name)

                candidate_entry = candidate_cache.get(details.email)
                if candidate_entry is None:
                    candidate = session.scalar(
                        select(Candidate).where(
                            func.lower(Candidate.email) == details.email.lower()
                        )
                    )
                    is_new_candidate = candidate is None
                    if candidate is None:
                        candidate = Candidate(
                            id=uuid4(),
                            email=details.email,
                            full_name=details.full_name,
                            phone=details.phone,
                        )
                    candidate_entry = (candidate, is_new_candidate)
                    candidate_cache[details.email] = candidate_entry
                candidate, is_new_candidate = candidate_entry

                if candidate.id not in application_cache:
                    existing_application = None
                    if not is_new_candidate:
                        existing_application = session.scalar(
                            select(Application).where(
                                Application.offer_id == args.offer_id,
                                Application.candidate_id == candidate.id,
                            )
                        )
                    application_cache[candidate.id] = (
                        existing_application.id if existing_application else None
                    )
                    if existing_application:
                        print(
                            f"Skipped already imported: {source.name} "
                            f"(application {existing_application.id})"
                        )
                        application_ids[str(existing_application.id)] = None
                        skipped += 1
                        continue
                elif application_cache[candidate.id] is not None:
                    existing_id = application_cache[candidate.id]
                    print(
                        f"Skipped already imported: {source.name} "
                        f"(application {existing_id})"
                    )
                    application_ids[str(existing_id)] = None
                    skipped += 1
                    continue

                try:
                    extracted_text, scanned_pdf = _extract_text(source)
                except (
                    BadZipFile,
                    OSError,
                    PackageNotFoundError,
                    PdfReadError,
                    UnicodeDecodeError,
                    ValueError,
                ) as exc:
                    warnings.append(
                        f"{source.name}: could not extract text ({type(exc).__name__}); skipped."
                    )
                    print(f"Warning: {warnings[-1]}")
                    skipped += 1
                    continue

                if scanned_pdf:
                    warnings.append(
                        f"{source.name}: PDF has no extractable text; it is probably scanned."
                    )
                    print(f"Warning: {warnings[-1]}")

                application_id = uuid4()
                document_id = uuid4()
                if args.dry_run:
                    application_cache[candidate.id] = application_id
                    application_ids[str(application_id)] = None
                    would_import += 1
                    print(f"Would import: {source.name} (application {application_id})")
                    continue

                if storage is None:
                    raise RuntimeError("Storage directory was not initialized.")
                if is_new_candidate and candidate.id not in added_candidate_ids:
                    session.add(candidate)
                    added_candidate_ids.add(candidate.id)

                storage_filename = f"{document_id}-{source.name}"
                destination = storage / storage_filename
                if len(os.fsencode(storage_filename)) > 255:
                    raise SystemExit(
                        f"Storage filename exceeds the filesystem limit: {source.name}"
                    )
                copied_files.append(destination)
                try:
                    shutil.copy2(source, destination)
                except OSError as exc:
                    raise SystemExit(
                        f"Could not copy {source.name} to {storage}; "
                        "set STORAGE_DIR to a writable path."
                    ) from exc

                application = Application(
                    id=application_id,
                    offer_id=args.offer_id,
                    candidate_id=candidate.id,
                    status=ApplicationStatus(args.status),
                )
                document = Document(
                    id=document_id,
                    application_id=application_id,
                    doc_type=DocumentType.CV,
                    filename=source.name,
                    storage_path=str(destination.resolve()),
                    mime_type=mimetypes.guess_type(source.name)[0]
                    or "application/octet-stream",
                    extracted_text=extracted_text,
                    is_purged=False,
                )
                session.add_all((application, document))
                application_cache[candidate.id] = application_id
                application_ids[str(application_id)] = None
                imported += 1
                print(f"Imported: {source.name} (application {application_id})")

            if args.dry_run:
                session.rollback()
                print("Dry run: no files copied and no database changes committed.")
            else:
                try:
                    session.commit()
                except IntegrityError as exc:
                    session.rollback()
                    raise SystemExit(
                        "CV import failed because a database constraint was violated; "
                        "the transaction was rolled back."
                    ) from exc
                committed = True
    finally:
        if not committed:
            for path in copied_files:
                path.unlink(missing_ok=True)
        engine.dispose()

    print("\nImport summary")
    print(f"Files seen: {len(input_files)}")
    print(f"Imported: {imported}")
    if args.dry_run:
        print(f"Would import: {would_import}")
    print(f"Skipped: {skipped}")
    print(f"Warnings: {len(warnings)}")
    print("Application IDs:")
    for application_id in application_ids:
        print(application_id)


if __name__ == "__main__":
    main()
