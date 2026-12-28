#!/usr/bin/env python3
"""Copy the data files to Cloudflare Pages (project donna-data), so the page and app get updates sooner.

Each upload is the complete set, because a deployment replaces everything. The page and app still use GitHub's copy
when it is newer. Does nothing without the Cloudflare key. Standard library only.

    CLOUDFLARE_API_TOKEN=... CLOUDFLARE_ACCOUNT_ID=... python3 scripts/publish_data.py
"""
import base64
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from datetime import date
from pathlib import Path

from update_bills import FIRST_CONGRESS, current_congress
from update_index import older_branch

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.cloudflare.com/client/v4"
PROJECT = "donna-data"
DATA_FILES = ("bills.js", "bills.json", "live.js", "live.json", "buzz.js", "buzz.json", "names.json", "common_names.json",
              "app/bills.json")
BRANCH_FILES = (("bill-index", "index.json"), ("bill-cards", "cards.json"))
STAMPS = (("bills", "generatedAt"), ("live", "checkedAt"), ("buzz", "checkedAt"))
HEADERS = "/*\n  Access-Control-Allow-Origin: *\n  Cache-Control: no-cache\n"


def branch_file(branch, name):
    """A file as it is now on one of the single-commit branches."""
    def git(*args):
        return subprocess.run(("git",) + args, cwd=ROOT, check=True, capture_output=True).stdout
    git("fetch", "-q", "--depth", "1", "origin", branch)
    return git("show", "FETCH_HEAD:" + name)


def has_branch(branch):
    return bool(subprocess.run(("git", "ls-remote", "--heads", "origin", branch), cwd=ROOT, check=True,
                               capture_output=True).stdout.strip())


def collect(root=ROOT, from_branch=branch_file, exists=has_branch, day=None):
    """{path on the site: bytes}. Raises if any file is missing: a part of the set must never be published. The last
    Congress's list and cards (index-119.json, cards-119.json) join the set once their branches exist."""
    files = {"/data/" + name: (root / "data" / name).read_bytes() for name in DATA_FILES}
    older = current_congress(day or date.today()) - 1
    for branch, name in BRANCH_FILES:
        files["/data/" + name] = from_branch(branch, name)
        old = older_branch(branch, older)
        if older >= FIRST_CONGRESS and exists(old):
            files[f"/data/{name.removesuffix('.json')}-{older}.json"] = from_branch(old, name)
    # The page reads this small file first, and downloads only what is newer than its own copy
    dates = {name: json.loads(files["/data/%s.json" % name]).get(stamp, "") for name, stamp in STAMPS}
    files["/data/stamps.json"] = json.dumps(dates).encode()
    return files


def content_type(path):
    return "text/javascript" if path.endswith(".js") else "application/json"


def digest(path, data):
    return hashlib.sha256(content_type(path).encode() + b"\0" + data).hexdigest()[:32]


def call(url, token, body=None, content_type=None):
    """One request to Cloudflare, returning its `result`."""
    headers = {"Authorization": "Bearer " + token, "User-Agent": "bill-tracker"}
    if content_type:
        headers["Content-Type"] = content_type
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers), timeout=60) as res:
            return json.load(res)["result"]
    except urllib.error.HTTPError as e:
        raise RuntimeError("Cloudflare answered %d to %s" % (e.code, url[len(API):])) from None


def form(fields):
    boundary = uuid.uuid4().hex
    parts = []
    for name, filename, value in fields:
        disposition = 'form-data; name="%s"' % name + ('; filename="%s"' % filename if filename else "")
        parts.append("--%s\r\nContent-Disposition: %s\r\n\r\n%s\r\n" % (boundary, disposition, value))
    return ("".join(parts) + "--%s--\r\n" % boundary).encode(), "multipart/form-data; boundary=" + boundary


def publish(files, env, send=call):
    token, account = env.get("CLOUDFLARE_API_TOKEN"), env.get("CLOUDFLARE_ACCOUNT_ID")
    if not token or not account:
        return False
    project = "%s/accounts/%s/pages/projects/%s" % (API, account, PROJECT)
    hashes = {path: digest(path, data) for path, data in files.items()}
    jwt = send(project + "/upload-token", token)["jwt"]

    def post(path, payload):
        return send(API + path, jwt, json.dumps(payload).encode(), "application/json")

    missing = set(post("/pages/assets/check-missing", {"hashes": list(hashes.values())}))
    batch = [{"key": hashes[p], "value": base64.b64encode(data).decode(), "base64": True,
              "metadata": {"contentType": content_type(p)}} for p, data in files.items() if hashes[p] in missing]
    if batch:
        post("/pages/assets/upload", batch)
    send(project + "/deployments", token, *form([("manifest", None, json.dumps(hashes)), ("_headers", "_headers", HEADERS)]))
    return True


def main():
    if publish(collect(), os.environ):
        print("Published the data files to Cloudflare.")
    else:
        print("::warning::No Cloudflare key: nothing published.")  # shows on the run, which stays green


if __name__ == "__main__":
    sys.exit(main())
