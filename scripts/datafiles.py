"""The data files the page loads (data/*.js: a JavaScript assignment, so the page also opens straight from disk) and
their plain JSON copies (data/*.json, read by the iPhone app). Standard library only."""
import json


def read_js(path, prefix):
    """The payload of a data file written as `prefix + JSON + ";"` (a header comment before it is fine), or None when
    the file is missing or unreadable."""
    try:
        text = path.read_text(encoding="utf-8")
        return json.loads(text[text.index(prefix) + len(prefix):].rstrip().rstrip(";"))
    except (OSError, ValueError):
        return None


def mirror_json(path, prefix):
    """Write the payload of `path` to the .json file beside it, when it differs. Returns whether it wrote. Run at the
    end of every run, so the copy catches up even on a run that changed nothing."""
    payload = read_js(path, prefix)
    if payload is None:
        return False
    out = path.with_suffix(".json")
    text = json.dumps(payload, indent=1, ensure_ascii=False) + "\n"
    try:
        if out.read_text(encoding="utf-8") == text:
            return False
    except OSError:
        pass
    out.write_text(text, encoding="utf-8")
    return True
