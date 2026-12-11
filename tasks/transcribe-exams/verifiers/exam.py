"""Read the booklet text and check transcription using the printed question and part boundaries."""

import json
import re
import unicodedata
from pathlib import Path

from pypdf import PdfReader

FILES = Path(__file__).resolve().parent.parent / "use-cases"
OUTPUT = "questions.json"
QUESTION_PAGES = {
    "1": [2], "2": [2], "3": [2], "4": [3], "5": [3], "6": [3], "7": [4], "8": [4], "9": [5], "10": [5], "11": [5],
    "12": [6], "13": [6], "14": [7], "15": [7], "16": [7], "17": [8], "18": [8], "19": [9], "20": [9], "21": [9],
    "22": [10], "23": [10], "24": [10], "25": [11], "26": [12], "27": [13], "28": [14], "29": [15], "30": [16],
    "31": [17], "32": [18], "33": [19], "34": [20], "35": [21], "36": [22, 23],
}
# Only these questions have distinct response prompts in the printed exam.
SUBQUESTION_ANCHORS = {
    "34": ("State the period", "State the amplitude", "represent the sinusoidal function"),
    "35": ("Use the simulation to determine", "The school district's superintendent worries"),
    "36": (
        "when Lubin poured it into the cup",
        "average rate of change in degrees per minute",
        "Interpret the value of the average rate of change",
        "To the nearest tenth of a minute",
    ),
}

HEADING = re.compile(r"^ *Algebra II – Aug\. ’26 \[\d+\](?: \[OVER\])? *$", re.M)
CONTINUATION = re.compile(r"^ *Question \d+ (?:is continued on the next page\.|continued) *$", re.M)


def normalize(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", text))


def expected_file(case, start, end):
    metadata = json.loads((FILES / f"{case}.json").read_text(encoding="utf-8"))
    (pdf_path,) = metadata["files"].values()
    book = PdfReader(FILES.parent / pdf_path)
    pages = {index: HEADING.sub("", book.pages[index - 1].extract_text()) for index in range(start, end + 1)}
    questions = {}
    for number, locations in QUESTION_PAGES.items():
        if not all(page in pages for page in locations):
            continue
        first, *continuations = locations
        text = pages[first]
        begin = re.search(rf"^ *{number} +(?=\S)", text, re.M).end()
        next_number = str(int(number) + 1)
        text = text[begin:]
        if QUESTION_PAGES.get(next_number) == [first]:
            text = text[:re.search(rf"^ *{next_number} +(?=\S)", text, re.M).start()]
        text = CONTINUATION.sub("", "\n".join([text, *(pages[page] for page in continuations)]))
        part_starts = []
        for anchor in SUBQUESTION_ANCHORS.get(number, ()):
            pattern = r"\s+".join(map(re.escape, anchor.replace("'", "’").split()))
            match = re.search(pattern, text)
            part_starts.append(text.rfind("\n", 0, match.start()) + 1)
        boundaries = [0, *part_starts, len(text)]
        prompt, *parts = [" ".join(text[a:b].split()) for a, b in zip(boundaries, boundaries[1:])]
        questions[number] = {"prompt": prompt, "subquestions": parts, "pages": locations}
    return {OUTPUT: json.dumps({"start_page": start, "end_page": end, "questions": questions}, indent=2) + "\n"}


def check_file(run, expected):
    want = json.loads(expected[OUTPUT])
    try:
        got = json.loads((Path(run) / "workspace" / OUTPUT).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        return {"correct": False, "reason": f"could not read {OUTPUT}: {error}"}
    if not isinstance(got, dict) or got.keys() != want.keys():
        return {"correct": False, "reason": f"{OUTPUT} must contain start_page, end_page and questions"}
    for key in ("start_page", "end_page"):
        if type(got[key]) is not int or got[key] != want[key]:
            return {"correct": False, "reason": f"{key} is {got[key]!r}, expected {want[key]}"}
    actual = got["questions"]
    if not isinstance(actual, dict) or actual.keys() != want["questions"].keys():
        found = list(actual) if isinstance(actual, dict) else actual
        return {"correct": False, "reason": f"question IDs are {found!r}, expected {list(want['questions'])}"}
    for number, question in want["questions"].items():
        answer = actual[number]
        if not isinstance(answer, dict) or answer.keys() != question.keys():
            return {"correct": False, "reason": f"question {number} must contain prompt, subquestions and pages"}
        sources = answer["pages"]
        if not isinstance(sources, list) or any(type(page) is not int for page in sources) or sources != question["pages"]:
            return {"correct": False, "reason": f"question {number} pages are {sources!r}, expected {question['pages']}"}
        if not isinstance(answer["prompt"], str) or normalize(answer["prompt"]) != normalize(question["prompt"]):
            return {"correct": False, "reason": f"question {number} prompt differs from the PDF: expected {question['prompt']!r}"}
        parts = answer["subquestions"]
        if not isinstance(parts, list) or len(parts) != len(question["subquestions"]):
            return {"correct": False, "reason": f"question {number} must contain {len(question['subquestions'])} subquestions"}
        for index, (part, expected_part) in enumerate(zip(parts, question["subquestions"]), 1):
            if not isinstance(part, str) or normalize(part) != normalize(expected_part):
                return {"correct": False, "reason": f"question {number} part {index} differs from the PDF: expected {expected_part!r}"}
    return {"correct": True, "reason": f"{OUTPUT} holds exactly the complete questions"}
