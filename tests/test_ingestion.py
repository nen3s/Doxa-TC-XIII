import asyncio
import json
import sys
from types import SimpleNamespace

import pytest
import pymupdf

from seed import ingest_chunks


def test_mapping_requires_scope_and_maps_by_filename(tmp_path):
    mapping_file = tmp_path / "mapping.csv"
    mapping_file.write_text(
        "cv_file,document_id,application_id,offer_id\nCV-1.pdf,doc-1,app-1,offer-1\n",
        encoding="utf-8",
    )

    assert ingest_chunks.parse_mapping(mapping_file) == {
        "CV-1.pdf": {
            "document_id": "doc-1",
            "application_id": "app-1",
            "offer_id": "offer-1",
        }
    }


def test_mapping_requires_document_id(tmp_path):
    mapping_file = tmp_path / "mapping.csv"
    mapping_file.write_text(
        "cv_file,application_id,offer_id\nCV-1.pdf,app-1,offer-1\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="document_id"):
        ingest_chunks.parse_mapping(mapping_file)


def test_upload_requires_complete_mapping_before_chunking(tmp_path, monkeypatch):
    (tmp_path / "CV-1.pdf").write_bytes(b"fixture")

    def unexpected_chunking(path):
        raise AssertionError("Should validate the mapping before reading a CV")

    monkeypatch.setattr(ingest_chunks, "chunk_pdf", unexpected_chunking)
    with pytest.raises(ValueError, match="mapping document_id manquant"):
        ingest_chunks.build_payloads(tmp_path, require_mapping=True)


def test_build_payloads_applies_mapping(tmp_path, monkeypatch):
    (tmp_path / "CV-1.pdf").write_bytes(b"fixture")
    chunk = SimpleNamespace(
        document_id="CV-1",
        filename="CV-1.pdf",
        section="EXPERIENCE",
        page=1,
        chunk_index=0,
        language="fr",
        duration_hint=None,
        text="Expérience professionnelle de test",
    )
    monkeypatch.setattr(ingest_chunks, "chunk_pdf", lambda path: [chunk])

    payloads = ingest_chunks.build_payloads(
        tmp_path,
        mapping={
            "CV-1.pdf": {
                "document_id": "doc-uuid-1",
                "application_id": "app-1",
                "offer_id": "offer-1",
            }
        },
        require_mapping=True,
    )

    assert payloads[0]["document_id"] == "doc-uuid-1"
    assert payloads[0]["application_id"] == "app-1"
    assert payloads[0]["offer_id"] == "offer-1"


def test_upload_batches_awaits_requests_and_closes_client(monkeypatch):
    class FakeClient:
        def __init__(self, token):
            self.token = token
            self.calls = []
            self.closed = False

        async def chunks_upsert(self, document_id, chunks):
            self.calls.append((document_id, chunks))

        async def close(self):
            self.closed = True

    clients = []

    def make_client(token):
        client = FakeClient(token)
        clients.append(client)
        return client

    monkeypatch.setattr(ingest_chunks, "BackendClient", make_client)
    payloads = [
        {"document_id": "doc-1", "chunk_index": index} for index in range(2)
    ] + [{"document_id": "doc-2", "chunk_index": 0}]

    uploaded = asyncio.run(ingest_chunks.upload_batches(payloads, "test-jwt"))

    assert uploaded == len(payloads)
    assert [(doc_id, len(chunks)) for doc_id, chunks in clients[0].calls] == [
        ("doc-1", 2),
        ("doc-2", 1),
    ]
    assert clients[0].closed


def test_upload_batches_closes_client_when_backend_fails(monkeypatch):
    class FakeClient:
        def __init__(self, token):
            self.closed = False

        async def chunks_upsert(self, document_id, chunks):
            raise RuntimeError("simulated failure")

        async def close(self):
            self.closed = True

    clients = []

    def make_client(token):
        client = FakeClient(token)
        clients.append(client)
        return client

    monkeypatch.setattr(ingest_chunks, "BackendClient", make_client)

    with pytest.raises(RuntimeError, match="simulated failure"):
        asyncio.run(
            ingest_chunks.upload_batches(
                [{"document_id": "doc-1", "text": "test"}], "test-jwt"
            )
        )
    assert clients[0].closed


def test_upload_batches_rejects_chunk_without_document_id():
    with pytest.raises(ValueError, match="document_id"):
        asyncio.run(ingest_chunks.upload_batches([{"text": "test"}], "test-jwt"))


def test_dry_run_batches_payloads_without_network(tmp_path):
    payloads = [{"text": str(index)} for index in range(ingest_chunks.BATCH_SIZE + 1)]

    output = ingest_chunks.write_dry_run(payloads, tmp_path / "dry-run.jsonl")

    lines = output.read_text(encoding="utf-8").splitlines()
    assert [len(json.loads(line)["chunks"]) for line in lines] == [
        ingest_chunks.BATCH_SIZE,
        1,
    ]


def test_pdf_chunker_extracts_a_section_and_closes_document(tmp_path):
    pdf_path = tmp_path / "synthetic.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "Expérience professionnelle\n2020-2022\nAnalyste BI\n"
        "Power BI et SQL pour le suivi des indicateurs de gestion.",
    )
    document.save(pdf_path)
    document.close()

    chunks = ingest_chunks.chunk_pdf(pdf_path)

    assert chunks
    assert chunks[0].section == "EXPERIENCE"
    assert "Power BI" in chunks[0].text


def test_docx_chunker_extracts_sections_without_fabricating_page_numbers(tmp_path):
    from docx import Document

    docx_path = tmp_path / "synthetic.docx"
    document = Document()
    document.add_paragraph("Expérience professionnelle")
    document.add_paragraph("2020-2022")
    document.add_paragraph("Analyste BI")
    document.add_paragraph("Power BI et SQL pour le suivi des indicateurs de gestion.")
    document.save(docx_path)

    payloads = ingest_chunks.build_payloads(
        tmp_path,
        mapping={
            "synthetic.docx": {
                "document_id": "doc-uuid-1",
                "application_id": "app-1",
                "offer_id": "offer-1",
            }
        },
        require_mapping=True,
    )

    assert payloads
    assert payloads[0]["document_id"] == "doc-uuid-1"
    assert payloads[0]["section"] == "EXPERIENCE"
    assert payloads[0]["page"] is None
    assert "Power BI" in payloads[0]["text"]


def test_cli_dry_run_processes_pdf_without_network(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    pdf_path = source / "CV-1.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "Expérience professionnelle\n2020-2022\n"
        "Analyste BI utilisant Power BI et SQL en banque.",
    )
    document.save(pdf_path)
    document.close()
    output = tmp_path / "dry-run.jsonl"

    monkeypatch.setattr(
        sys,
        "argv",
        ["ingest_chunks.py", "--input-dir", str(source)],
    )
    monkeypatch.setattr(ingest_chunks, "OUT_DRY", output)
    monkeypatch.setattr(
        ingest_chunks,
        "llm_embed",
        lambda texts, input_type: pytest.fail("Dry-run must not request embeddings"),
    )

    ingest_chunks.main()

    payload = json.loads(output.read_text(encoding="utf-8").splitlines()[0])
    assert payload["chunks"][0]["filename"] == "CV-1.pdf"
    assert "embedding" not in payload["chunks"][0]


def test_cli_send_requires_jwt_before_any_upload(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["ingest_chunks.py", "--send"])
    monkeypatch.delenv("INGEST_JWT", raising=False)

    with pytest.raises(SystemExit) as exc_info:
        ingest_chunks.main()

    assert exc_info.value.code == 2


def test_cli_send_requires_mapping_before_any_upload(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["ingest_chunks.py", "--send"])
    monkeypatch.setenv("INGEST_JWT", "test-token")

    with pytest.raises(SystemExit) as exc_info:
        ingest_chunks.main()

    assert exc_info.value.code == 2
