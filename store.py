"""Safe reading and writing of the JSON files."""
import json
import os
import threading

from django.conf import settings

LOCK = threading.RLock()  # hold while reading and then saving


class DataError(Exception):
    pass


def load(name):
    """Return the whole document of students.json or courses.json."""
    path = settings.BASE_DIR / f"{name}.json"
    if not path.exists():
        return {name: []}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data[name], list):
            raise ValueError("not a list")
    except (OSError, ValueError, KeyError, TypeError) as error:
        # Stop here so that a damaged file is never overwritten
        raise DataError(f"{path.name} could not be read: {error}")
    return data


def save(name, data):
    path = settings.BASE_DIR / f"{name}.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)  # atomic: no half-written file


def next_id(data):
    highest = max((int(s["student_id"][3:]) for s in data["students"]), default=0)
    return f"STU{max(highest, data.get('last_id', 0)) + 1:03d}"
