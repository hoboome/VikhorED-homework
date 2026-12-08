"""Командная строка транслятора варианта 6."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from translator import translate


def write_json(path, value):
    """Сформировать JSON и заменить целевой файл после успешной записи."""
    payload = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    temp_path = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=".",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            temp_file.write(payload)
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def main(argv=None):
    """Прочитать stdin, записать JSON и вернуть код завершения."""
    parser = argparse.ArgumentParser(description="Конвертер в JSON, вариант 6")
    parser.add_argument(
        "-o", "--output", type=Path, required=True, help="путь к файлу JSON"
    )
    args = parser.parse_args(argv)
    try:
        source = sys.stdin.buffer.read().decode("utf-8-sig")
        value, messages = translate(source)
        write_json(args.output, value)
    except (ValueError, OSError, RecursionError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1
    for message in messages:
        print(message)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
