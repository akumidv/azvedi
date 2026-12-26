"""Print the text of a PDF, page by page. Needs pypdf; azvedi runs it as a command and never imports it."""

import sys

from pypdf import PdfReader


def main() -> None:
    """Print every page after a line with its number."""
    for number, page in enumerate(PdfReader(sys.argv[1]).pages, 1):
        print(f"=== page {number} ===")
        print(page.extract_text())


if __name__ == "__main__":
    main()
