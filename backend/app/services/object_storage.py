"""Private S3-compatible storage for candidate documents."""
import asyncio
import io
import logging
from functools import lru_cache
from pathlib import PurePosixPath
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import get_settings
from app.core.errors import AppError, ErrorCode

logger = logging.getLogger(__name__)

MAX_DOCUMENT_SIZE = 15 * 1024 * 1024


def validate_candidate_document(filename: str | None, content: bytes) -> tuple[str, str]:
    safe_filename = PurePosixPath((filename or "").replace("\\", "/")).name
    if not safe_filename or len(safe_filename) > 255 or not content:
        raise AppError(ErrorCode.VALIDATION_ERROR, "A non-empty document filename and file are required")
    if len(content) > MAX_DOCUMENT_SIZE:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Document exceeds the 15 MiB upload limit")

    extension = PurePosixPath(safe_filename).suffix.lower()
    if extension == ".pdf" and content.startswith(b"%PDF-"):
        return safe_filename, "application/pdf"
    if extension == ".docx":
        try:
            with ZipFile(io.BytesIO(content)) as archive:
                names = set(archive.namelist())
        except BadZipFile as exc:
            raise AppError(ErrorCode.VALIDATION_ERROR, "The uploaded DOCX file is invalid") from exc
        if {"[Content_Types].xml", "word/document.xml"}.issubset(names):
            return safe_filename, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    raise AppError(ErrorCode.VALIDATION_ERROR, "Only valid PDF and DOCX documents are accepted")


def get_documents_bucket() -> str:
    bucket = get_settings().documents_bucket
    return bucket


def storage_uri_for_key(key: str) -> str:
    return f"s3://{get_documents_bucket()}/{key}"


def _key_from_storage_uri(storage_uri: str) -> str:
    parsed = urlsplit(storage_uri)
    if parsed.scheme != "s3" or parsed.netloc != get_documents_bucket() or not parsed.path.strip("/"):
        raise AppError(ErrorCode.INTERNAL_ERROR, "Stored document reference is invalid")
    return parsed.path.lstrip("/")


def is_object_storage_uri(storage_path: str) -> bool:
    return storage_path.startswith("s3://")


@lru_cache(maxsize=1)
def get_s3_client():
    settings = get_settings()
    access_key = settings.aws_access_key_id.get_secret_value() if settings.aws_access_key_id else ""
    secret_key = settings.aws_secret_access_key.get_secret_value() if settings.aws_secret_access_key else ""
    if not all(
        (
            settings.aws_endpoint_url_s3,
            settings.aws_region,
            access_key,
            secret_key,
            settings.documents_bucket,
        )
    ):
        raise AppError(ErrorCode.STORAGE_UNAVAILABLE, "Object storage credentials and settings are required")

    return boto3.client(
        "s3",
        endpoint_url=settings.aws_endpoint_url_s3,
        region_name=settings.aws_region,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def _raise_storage_error(operation: str, exc: BotoCoreError | ClientError) -> None:
    logger.error("Object storage %s failed (%s)", operation, type(exc).__name__)
    raise AppError(ErrorCode.STORAGE_UNAVAILABLE) from exc


async def upload_document_object(key: str, content: bytes, content_type: str) -> None:
    client = get_s3_client()
    try:
        await asyncio.to_thread(
            client.put_object,
            Bucket=get_documents_bucket(),
            Key=key,
            Body=content,
            ContentType=content_type,
            ContentDisposition="attachment",
        )
    except (BotoCoreError, ClientError) as exc:
        _raise_storage_error("upload", exc)


async def read_document_object(storage_uri: str) -> bytes:
    bucket = get_documents_bucket()
    key = _key_from_storage_uri(storage_uri)
    client = get_s3_client()

    def read_body() -> bytes:
        response = client.get_object(Bucket=bucket, Key=key)
        body = response["Body"]
        try:
            return body.read()
        finally:
            body.close()

    try:
        return await asyncio.to_thread(read_body)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code")
        if code in {"NoSuchKey", "NotFound", "404"}:
            raise AppError(ErrorCode.NOT_FOUND, "Stored document was not found") from exc
        _raise_storage_error("download", exc)
    except BotoCoreError as exc:
        _raise_storage_error("download", exc)


async def delete_document_object(storage_uri: str) -> None:
    if not is_object_storage_uri(storage_uri):
        return
    bucket = get_documents_bucket()
    key = _key_from_storage_uri(storage_uri)
    client = get_s3_client()
    try:
        await asyncio.to_thread(client.delete_object, Bucket=bucket, Key=key)
    except (BotoCoreError, ClientError) as exc:
        _raise_storage_error("delete", exc)
