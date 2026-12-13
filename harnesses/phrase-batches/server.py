"""Batch keyword scoring with exact checks on probabilistic candidates."""

import csv
import json
import re
import sys
import unicodedata
from decimal import Decimal
from fractions import Fraction
from hashlib import blake2b
from pathlib import Path

from batches import batches


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def bits(word):
    digest = blake2b(word.encode(), digest_size=3).digest()
    return (1 << digest[0]) | (1 << digest[1]) | (1 << digest[2])


def fingerprint(words):
    mask = 0
    for word in words:
        mask |= bits(word)
    return mask


def select_context(text, masks, overlap):
    """Keep candidate windows separate so distant words never form a new phrase."""
    words = normalize(text).split()
    chunks = []
    for start in range(0, len(words), 6):
        chunk = " ".join(words[start : start + 6 + overlap])
        present = fingerprint(re.findall(r"\w+", chunk))
        if any(present & mask == mask for mask in masks):
            chunks.append(chunk)
    return chunks


def literal_groups(groups, prompt):
    """Admit alternatives only when every required phrase occurs in the supplied prompt."""
    source = normalize(prompt)

    def supported(alt):
        return all(re.search(r"(?<!\w)" + re.escape(normalize(p)) + r"(?!\w)", source) for p in alt if not p.startswith("!"))

    result = [[alt for alt in group if supported(alt)] for group in groups]
    if not all(result):
        raise ValueError("No literal alternative for a rubric group")
    return result


def score(groups, prompt, file=None, rows=None, student="student_id", answer="answer"):
    if (file is None) == (rows is None):
        raise ValueError("Give one file or inline rows")
    if file is not None:
        path = Path(file).resolve()
        if not path.is_relative_to(Path.cwd()) or path.suffix not in {".json", ".csv"}:
            raise ValueError("Expected workspace CSV or JSON")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            data = json.load(stream) if path.suffix == ".json" else csv.DictReader(stream)
            rows = [(item[student], item[answer]) for item in data]
    return evaluate(literal_groups(groups, prompt), rows, "exact")


def evaluate(groups, rows, mode, stats=None):
    if mode not in {"plain", "exact", "seen", "set", "bloom", "random", "lsh", "ordered", "reuse", "combined"}:
        raise ValueError(f"Unknown scoring mode: {mode}")
    # Each alternative is a conjunction. Leading ! means that phrase must be absent.
    rules = [[[(normalize(term.removeprefix("!")), not term.startswith("!")) for term in alt] for alt in group] for group in groups]
    if not rules or not all(rules) or any(not any(p and yes for p, yes in alt) for group in rules for alt in group):
        raise ValueError("Each alternative needs a required phrase")
    patterns = {}
    for group in rules:
        for alt in group:
            for phrase, _ in alt:
                if not phrase:
                    raise ValueError("Empty phrase")
                patterns[phrase] = re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)")
    texts = [normalize(text) for _, text in rows]
    bloom = mode in {"bloom", "combined"}
    tokens = {p: set(re.findall(r"\w+", p)) for p in patterns} if bloom or mode == "set" else {}
    probes = {p: fingerprint(words) for p, words in tokens.items()} if bloom else {}
    seen = 0
    results = [None] * len(rows)
    cache = {}
    reuse = mode in {"ordered", "reuse", "combined"}
    for batch in batches(texts, mode):
        previous = {}
        for index in batch:
            text = texts[index]
            lookup = mode != "plain"
            if mode == "seen":
                mask = bits(text)
                lookup = seen & mask == mask
                seen |= mask
            if lookup and text in cache:
                results[index] = cache[text]
                continue
            if bloom:
                present = fingerprint(re.findall(r"\w+", text))
            if mode == "set":
                words = set(re.findall(r"\w+", text))
            hits = set()
            current = {}
            for phrase, pattern in patterns.items():
                if mode == "set" and not tokens[phrase] <= words:
                    continue
                if bloom and present & probes[phrase] != probes[phrase]:
                    continue
                # Exact occurrence in an unchanged word sequence can be reused.
                if reuse and phrase in previous and previous[phrase] in text:
                    match = previous[phrase]
                else:
                    if stats is not None:
                        stats["searches"] += 1
                    found = pattern.search(text)
                    if not found:
                        continue
                    match = None
                    if reuse and found.start() > 0 and found.end() < len(text):
                        match = text[found.start() - 1 : found.end() + 1]
                if match:
                    current[phrase] = match
                hits.add(phrase)
            previous = current
            count = sum(any(all((p in hits) == yes for p, yes in alt) for alt in group) for group in rules)
            value = Fraction(3 * count, len(rules)) + 1
            decimal = Decimal(value.numerator) / value.denominator
            if decimal != value:
                raise ValueError("Nonterminating score")
            results[index] = str(decimal)
            if mode != "plain":
                cache[text] = results[index]
    return "\n".join(f"{row[0]}: {value}" for row, value in zip(rows, results, strict=True))


def array(items):
    return {"type": "array", "items": items}


STRING = {"type": "string"}
TOOL = {
    "name": "score",
    "description": 'Score 1-4. Supply the verbatim user prompt. Discards alternatives with required phrases absent from prompt. groups = list of groups, each a list of OR alternatives, each a list of AND phrases. Prefix exclusions with !. Example [[["a"],["b","!no b"]],[["c","d"]]]. rows = [[student,answer],...]. File columns default to student_id, answer. Set student and answer for other names.',
    "inputSchema": {
        "type": "object",
        "required": ["groups", "prompt"],
        "additionalProperties": False,
        "properties": {"prompt": STRING, "groups": array(array(array(STRING))), "rows": array(array(STRING)), "file": STRING, "student": STRING, "answer": STRING},
    },
}


def respond(method, params):
    if method == "initialize":
        return {"protocolVersion": params["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "rubric", "version": "1"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call" and params["name"] == "score":
        try:
            text = score(**params["arguments"])
        except (ValueError, TypeError, KeyError, OSError, AttributeError) as error:
            return {"content": [{"type": "text", "text": str(error)}], "isError": True}
        return {"content": [{"type": "text", "text": text}]}
    raise LookupError(method)


if __name__ == "__main__":
    for line in sys.stdin:
        request = json.loads(line)
        if "id" in request:
            reply = {"jsonrpc": "2.0", "id": request["id"]}
            try:
                reply["result"] = respond(request["method"], request.get("params", {}))
            except LookupError:
                reply["error"] = {"code": -32601, "message": "Unknown method or tool"}
            print(json.dumps(reply), flush=True)
