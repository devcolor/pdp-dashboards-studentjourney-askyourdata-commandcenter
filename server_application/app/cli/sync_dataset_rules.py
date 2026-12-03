"""Copy each dataset's source.yaml from normalized-data-model/sources into the API's own package.

The hosted API is bundled from server_application/ alone, so it can't read
normalized-data-model/. It reads these copies instead (app/services/uploads/datasets.py), and a
test fails while they differ from the originals. Run after changing a source.yaml:
mise run api:sync-dataset-rules
"""

import shutil

from app.services.uploads.datasets import PACKAGED_SOURCES_FOLDER, REPOSITORY_SOURCES_FOLDER


def sync() -> list[str]:
    """Make the packaged copies match the originals exactly. Returns the datasets copied."""
    if PACKAGED_SOURCES_FOLDER.exists():
        shutil.rmtree(PACKAGED_SOURCES_FOLDER)
    copied = []
    for spec_file in sorted(REPOSITORY_SOURCES_FOLDER.glob("*/source.yaml")):
        target = PACKAGED_SOURCES_FOLDER / spec_file.parent.name / "source.yaml"
        target.parent.mkdir(parents=True)
        shutil.copyfile(spec_file, target)
        copied.append(spec_file.parent.name)
    return copied


if __name__ == "__main__":
    names = sync()
    print(f"Copied {len(names)} dataset rules into {PACKAGED_SOURCES_FOLDER}")
