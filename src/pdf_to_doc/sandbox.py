"""The sandbox entry point: converts one source file inside a throwaway container (ADR 0004).

The source file's bytes come in on stdin. Each output goes out on stdout as a part:
a line with its format and its length in bytes, then the output itself. Events go
out on stderr, one JSON object per line, and never carry any of the file's content.
Its settings are the OCR thread count, in `PDF_TO_DOC_OCR_THREADS`, and kept images, in
`PDF_TO_DOC_KEEP_IMAGES`.
"""

import json
import os
import sys
from dataclasses import asdict
from typing import BinaryIO

from pdf_to_doc.conversion import convert
from pdf_to_doc.exit_codes import EXIT_FAILED, EXIT_MODELS_MISSING, EXIT_OK, REFUSAL_EXIT_CODES
from pdf_to_doc.intake import IntakeError, TooLarge, UnsupportedFormat
from pdf_to_doc.ocr import OcrEngine
from pdf_to_doc.ocr_models import ModelsMissing
from pdf_to_doc.progress import Opened, Progress

KEEP_IMAGES_VARIABLE = "PDF_TO_DOC_KEEP_IMAGES"
# A page's counts of marks and notes, as `PageSummary` names them.
_MARKUP_COUNTS = ("highlights", "underlines", "strikeouts", "marks_over_no_text", "notes")


def keep_images_setting(keep_images: bool) -> str:
    """The value of `KEEP_IMAGES_VARIABLE` that asks the sandbox to keep images, or to read scans with OCR."""
    return "1" if keep_images else "0"


# Unset or empty, the variable reads scans with OCR, as an empty setting counts as none.
_KEEP_IMAGES = {keep_images_setting(keep): keep for keep in (False, True)} | {"": False}


def main() -> int:
    """The command the sandbox container runs.

    Only the parts reach stdout, and only the events stderr. Anything else written
    to them, such as Paddle's own messages from its C++ side or a library's warning,
    goes nowhere: the standard streams are pointed at the null device, and the
    parts and events go out through copies of them made first. A kept-images setting
    of any other value stops it before it reads the source file, with an error the
    launcher takes for a broken protocol.
    """
    keep_images = _KEEP_IMAGES[os.environ.get(KEEP_IMAGES_VARIABLE, "")]
    stdout = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    stderr = os.fdopen(os.dup(sys.stderr.fileno()), "wb")
    nowhere = os.open(os.devnull, os.O_WRONLY)
    os.dup2(nowhere, sys.stdout.fileno())
    os.dup2(nowhere, sys.stderr.fileno())
    os.close(nowhere)
    return run(sys.stdin.buffer, stdout, stderr, keep_images=keep_images)


def run(
    stdin: BinaryIO, stdout: BinaryIO, stderr: BinaryIO, *, ocr: OcrEngine | None = None, keep_images: bool = False
) -> int:
    """Convert the source file on `stdin` into both outputs, or Markdown only for a DOCX,
    and return the exit code. `keep_images` keeps scans and pictures as images. `ocr`
    replaces the default OCR engine, for tests."""

    def report(update: Opened | Progress) -> None:
        _send(stderr, {"event": "opened" if isinstance(update, Opened) else "progress", **asdict(update)})

    try:
        # No password reaches the sandbox, so a PDF that needs one is refused.
        result = convert(stdin.read(), to={"markdown", "docx"}, ocr=ocr, progress=report, keep_images=keep_images)
    except IntakeError as error:
        exit_code = REFUSAL_EXIT_CODES[type(error)]
        _send(stderr, _refusal_event(error))
        return exit_code
    except Exception as error:
        # An error's message can quote what it was reading, so only its type goes out.
        _send(stderr, {"event": "failure", "error": type(error).__name__})
        return EXIT_MODELS_MISSING if isinstance(error, ModelsMissing) else EXIT_FAILED
    summary = asdict(result.summary)
    if summary["images_lowered_to"] is None:
        # Said only when images were lowered, so that every other summary goes out as before
        # images could be: what the web app reads is checked field by field.
        del summary["images_lowered_to"]
    for page in summary["pages"]:
        for count in _MARKUP_COUNTS:
            if not page[count]:
                del page[count]  # likewise, only a page with marks or notes says how many
    _send(stderr, {"event": "summary", **summary})
    for name, output in result.outputs.items():
        stdout.write(f"{name} {len(output)}\n".encode("ascii") + output)
    stdout.flush()
    return EXIT_OK


def _refusal_event(error: IntakeError) -> dict[str, object]:
    """The refusal event: the error's type, and what the web needs to explain it."""
    match error:
        case UnsupportedFormat(found=found):
            details: dict[str, object] = {"found": found}
        case TooLarge(unit=unit, size=size, limit=limit):
            details = {"unit": unit, "size": size, "limit": limit}
        case _:
            details = {}
    return {"event": "refusal", "kind": type(error).__name__, **details}


def _send(stderr: BinaryIO, event: dict[str, object]) -> None:
    """One event, as soon as it happens."""
    stderr.write(json.dumps(event).encode("ascii") + b"\n")
    stderr.flush()


if __name__ == "__main__":
    sys.exit(main())
