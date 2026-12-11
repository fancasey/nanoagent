"""Pi's stdio MCP server for deterministic exam and grading operations."""

import json
import sys

from documents import read_exam, write_exam
from grading import calibrate, grade_logic, score_keywords, score_selections

STRING = {"type": "string"}
INTEGER = {"type": "integer"}


def array(items):
    return {"type": "array", "items": items}


def object_schema(fields, required=None):
    return {"type": "object", "properties": fields, "required": list(fields) if required is None else required, "additionalProperties": False}


def tool(function, description, fields, required=None):
    return {"name": function.__name__, "description": description, "inputSchema": object_schema(fields, required)}


FILE_PAGES = {"pdf": STRING, "start": INTEGER, "end": INTEGER}
SPAN = {"type": "array", "items": INTEGER, "minItems": 3, "maxItems": 3, "description": "Page, first line, last line, inclusive."}
ALTERNATIVE = object_schema({"all_of": array(STRING), "none_of": array(STRING)}, ["all_of"])
FUNCTIONS = {function.__name__: function for function in (grade_logic, score_keywords, score_selections, calibrate, read_exam, write_exam)}
TOOLS = [
    tool(grade_logic, "Grade case-sensitive Boolean expressions with NOT, AND, XOR and OR. Returns exact truth-table matches or the minimum supported tree edit count per submission.", {
        "key": STRING, "variables": array(STRING), "column": STRING, "responses_csv": STRING, "student_column": STRING,
    }, ["key", "variables", "column", "responses_csv"]),
    tool(score_keywords, "Score equally weighted phrase groups on the 1–4 scale using NFKC, case folding and word boundaries. Each group is an array of alternatives. Read CSV or JSON responses or provide inline answers.", {
        "groups": array(array(ALTERNATIVE)), "responses_file": STRING, "student_field": STRING, "answer_field": STRING,
        "answers": array(object_schema({"student": STRING, "answer": STRING})),
    }, ["groups"]),
    tool(score_selections, "Write multiple-select grades from a CSV key and response export. Key headers: Question, Correct Options, Points, Wrong Option Deduction, Status. Responses: Student, Question, Selected Options.", {
        "key_csv": STRING, "responses_csv": STRING, "output_csv": STRING,
    }),
    tool(calibrate, "Choose the approved rubric weights with the least cumulative grade-band distance, in candidate order on ties. Read criteria from named columns, candidate names from Rubric, and targets from Count in band order or historical percentages.", {
        "responses_csv": STRING, "candidates_csv": STRING, "criteria": array(STRING), "cutoffs": array(INTEGER),
        "max_level": INTEGER, "target_csv": STRING, "historical_csv": STRING, "historical_field": STRING,
    }, ["responses_csv", "candidates_csv", "criteria", "cutoffs", "max_level"]),
    tool(read_exam, "Read extracted PDF lines with 1-based page and line numbers. Keeps the source text and formatting artifacts.", FILE_PAGES),
    tool(write_exam, "Write verbatim PDF question text from selected line spans. Exclude headings and incomplete questions. Prompt is a list of spans, each subquestion is a separate list of spans. Keys are printed question numbers.", {
        **FILE_PAGES,
        "questions": {"type": "object", "additionalProperties": object_schema({"prompt": array(SPAN), "subquestions": array(array(SPAN))})},
        "output_json": STRING,
    }),
]


def answer(method, params):
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "grading-tools", "version": "1"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        try:
            result = FUNCTIONS[params["name"]](**params.get("arguments", {}))
            text = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)
        except (ValueError, TypeError, KeyError, OSError, ImportError, ArithmeticError, RecursionError, SyntaxError) as error:
            return {"content": [{"type": "text", "text": f"{type(error).__name__}: {error}"}], "isError": True}
        return {"content": [{"type": "text", "text": text}], "isError": False}
    raise LookupError(method)


if __name__ == "__main__":
    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        reply = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            reply["result"] = answer(request["method"], request.get("params") or {})
        except LookupError as error:
            reply["error"] = {"code": -32601, "message": f"unknown method {error}"}
        print(json.dumps(reply), flush=True)
