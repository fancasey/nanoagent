"""Extract PDF text once per page and copy designated spans into a question bank."""

import json
from functools import cache

from grading import workspace_path


@cache
def reader(path):
    from pypdf import PdfReader

    return PdfReader(path)


@cache
def lines(path, page):
    return reader(path).pages[page - 1].extract_text().splitlines()


def read_exam(pdf, start, end):
    path = workspace_path(pdf)
    if not 1 <= start <= end <= len(reader(path).pages):
        raise ValueError("page range is outside the PDF")
    return {str(page): "\n".join(f"{index}: {text}" for index, text in enumerate(lines(path, page), 1))
            for page in range(start, end + 1)}


def write_exam(pdf, start, end, questions, output_json):
    path = workspace_path(pdf)
    if not 1 <= start <= end <= len(reader(path).pages):
        raise ValueError("page range is outside the PDF")

    def copy(spans, pages):
        if not spans:
            raise ValueError("each prompt or part needs at least one span")
        text = []
        for page, first, last in spans:
            if not start <= page <= end:
                raise ValueError(f"page {page} falls outside the requested range")
            raw = lines(path, page)
            if not 1 <= first <= last <= len(raw):
                raise ValueError(f"invalid line span on page {page}")
            pages.add(page)
            joined = "\n".join(raw[first - 1:last]).strip()
            text.append(joined)
        return "\n".join(text)

    result = {}
    for number, entry in questions.items():
        pages = set()
        prompt = copy(entry["prompt"], pages)
        prompt = prompt.removeprefix(f"{number} ").lstrip()
        parts = [copy(part, pages) for part in entry["subquestions"]]
        result[number] = {"prompt": prompt, "subquestions": parts, "pages": sorted(pages)}
    artifact = {"start_page": start, "end_page": end, "questions": result}
    workspace_path(output_json).write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"questions": list(result), "output": output_json}
