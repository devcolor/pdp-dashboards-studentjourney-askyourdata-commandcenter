"""Upload a college's own data: check it, load it into its table, file it, and log it.

The flow (data/colleges/README.md), one module per stage:
- datasets: which colleges and datasets there are, each dataset's rules from its source.yaml.
- checks: the file's shape and every value against those rules. No database needed.
- matching: its Student_GUIDs against the college's PDP students.
- ingest: if it passed, the college's rows replaced and the upload logged in one transaction,
  then the file kept (filing). Also the upload log the page lists.
- guidance: why each problem matters and how to fix it, so every issue says both.

Student IDs arrive already anonymized: the college makes each Student_GUID from its real ID with a
key only it holds (normalized-data-model/tools/anonymize_ids.py, or the same hash in the browser).
The server never receives a real ID; one in the wrong format is never stored.
"""
