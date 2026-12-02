"""Local file tools for reading, listing, writing, and searching resume text."""

import re
from contextlib import suppress
from datetime import datetime, timezone
from os import fstat
from pathlib import Path
from stat import S_ISREG
from tempfile import NamedTemporaryFile
from typing import BinaryIO
from xml.etree.ElementTree import ParseError, iterparse
from zipfile import BadZipFile, ZipFile
from zlib import error as DecompressionError


def _read_docx(source: BinaryIO) -> str:
    """Extract paragraphs and table text from the DOCX document body."""
    with ZipFile(source) as archive, archive.open("word/document.xml") as document:
        events = iterparse(document, events=("start", "end"))
        _, root = next(events)
        namespace, separator, local_name = root.tag.rpartition("}")
        if not separator or local_name != "document":
            raise ValueError("Invalid DOCX document XML")

        prefix = namespace + separator
        text_tag = prefix + "t"
        separators = {
            prefix + "p": "\n",
            prefix + "tab": "\t",
            prefix + "br": "\n",
            prefix + "cr": "\n",
        }
        return "".join(
            (element.text or "") if element.tag == text_tag
            else separators.get(element.tag, "")
            for event, element in events
            if event == "end"
        ).removesuffix("\n")


def read_file(filepath: str) -> dict:
    """Extract text from a PDF, UTF-8 TXT, or DOCX resume.

    Return content, name, file_type, and size_bytes, plus pages for PDFs.
    An unreadable or unsupported file produces an error message in the result.
    """
    if not filepath:
        return {"error": "Empty file path"}

    try:
        file = Path(filepath)
        file_type = file.suffix.lower().removeprefix(".")
        if file_type not in {"pdf", "txt", "docx"}:
            return {"error": "Unsupported file type. Expected PDF, TXT, or DOCX."}

        with file.open("rb") as source:
            response = {
                "name": str(file),
                "file_type": file_type,
                "size_bytes": fstat(source.fileno()).st_size,
            }

            if file_type == "pdf":
                import pymupdf

                with pymupdf.open(stream=source.read(), filetype="pdf") as document:
                    if not document.is_pdf:
                        return {"error": "The file is not a PDF."}

                    response["pages"] = len(document)
                    content = "\n".join(page.get_text() for page in document).strip()
            elif file_type == "docx":
                content = _read_docx(source)
            else:
                content = source.read().decode("utf-8-sig")

        response["content"] = content
        return response
    except UnicodeDecodeError:
        return {"error": "Unable to decode the file as text."}
    except (BadZipFile, DecompressionError, KeyError, ParseError):
        return {"error": "The DOCX file is malformed."}
    except (ImportError, OSError, RuntimeError, TypeError, ValueError) as exc:
        return {"error": f"Unable to read {filepath}: {exc}"}



def list_files(directory: str, extension: str | None = None) -> list:
    """List direct files by name with byte sizes and UTC modification timestamps.

    An optional extension is case-insensitive and accepts a leading dot.
    Raise OSError if the directory cannot be opened.
    """
    suffix = "." + extension.lower().removeprefix(".") if extension else None
    files = []
    for entry in sorted(Path(directory).iterdir()):
        if suffix is not None and entry.suffix.lower() != suffix:
            continue

        try:
            metadata = entry.stat()
        except FileNotFoundError:
            continue
        if not S_ISREG(metadata.st_mode):
            continue

        files.append({
            "name": entry.name,
            "size_bytes": metadata.st_size,
            "modified_at": datetime.fromtimestamp(metadata.st_mtime, timezone.utc).isoformat(),
        })
    return files


def write_file(filepath: str, content: str) -> dict:
    """Create parent directories and atomically replace the file with UTF-8 text.

    Return a success flag and include an error message if the write fails.
    """
    if not filepath:
        return {"success": False, "error": "Empty file path"}

    temporary_file = None
    try:
        file = Path(filepath)
        file.parent.mkdir(parents=True, exist_ok=True)

        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=file.parent, delete=False
        ) as output:
            temporary_file = Path(output.name)
            output.write(content)

        temporary_file.replace(file)
        temporary_file = None
        return {"success": True}
    except (OSError, TypeError, ValueError) as exc:
        return {"success": False, "error": f"Unable to write {filepath}: {exc}"}
    finally:
        if temporary_file is not None:
            with suppress(OSError):
                temporary_file.unlink(missing_ok=True)


def search_in_file(filepath: str, keyword: str) -> dict:
    """Find case-insensitive literal matches in extracted text.

    Return the match count, original text, zero-based start and exclusive end
    offsets, and up to 50 characters on either side of each match.
    """
    if not isinstance(keyword, str) or not keyword:
        return {"error": "Keyword must be a non-empty string."}

    result = read_file(filepath)
    if "error" in result:
        return result

    content = result["content"]
    context_radius = 50
    matches = []
    for match in re.finditer(re.escape(keyword), content, re.IGNORECASE):
        start, end = match.span()
        matches.append(
            {
                "match": match.group(),
                "start": start,
                "end": end,
                "context": content[max(0, start - context_radius) : end + context_radius],
            }
        )

    return {
        "name": result["name"],
        "keyword": keyword,
        "match_count": len(matches),
        "matches": matches,
    }
