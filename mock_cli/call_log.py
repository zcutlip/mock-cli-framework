import json
import os


def write_call_log_line(path, record):
    # a single O_APPEND write keeps concurrent mock invocations from
    # interleaving lines; errors propagate so a broken log is never
    # hidden
    dirname = os.path.dirname(str(path))
    if dirname:
        os.makedirs(dirname, exist_ok=True)
    line = json.dumps(record, sort_keys=True,
                      ensure_ascii=False).encode("utf-8") + b"\n"
    flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY
    fd = os.open(str(path), flags, 0o644)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


def read_call_log(path):
    if not os.path.exists(str(path)):
        return []
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(
                    f"line {line_number}: not a JSON object") from e
            if not isinstance(record, dict):
                raise ValueError(
                    f"line {line_number}: not a JSON object")
            records.append(record)
    return records
