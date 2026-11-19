"""Convert this project's MariaDB SQL dump to MySQL 8 without editing row text.

Export using --complete-insert --skip-extended-insert --skip-hex-blob.
Only CREATE TABLE declarations and native UUID column values are changed.
"""
import argparse
from pathlib import Path
import re
import uuid


CREATE = re.compile(rb'^CREATE TABLE `([^`]+)` \(')
UUID_COLUMN = re.compile(rb'^(\s*`([^`]+)`\s+)uuid\b', re.I)
INSERT = re.compile(rb'^INSERT INTO `([^`]+)` \((.*?)\) VALUES \((.*)\);\s*$')
COLLATION = re.compile(rb'(\bCOLLATE\s*=?\s*)(?:utf8mb4_)?uca1400_ai_ci\b', re.I)
TEXT_DEFAULT = re.compile(
    rb"(^\s*`[^`]+`\s+(?:tinytext|text|mediumtext|longtext|tinyblob|blob|mediumblob|longblob|json)\b.*?)"
    rb"\bDEFAULT\s+('(?:[^'\\]|\\.|'')*')", re.I,
)


def split_values(data):
    """Split one dump row, preserving quoted commas, escaped quotes and bytes."""
    parts, start, index, quote = [], 0, 0, None
    while index < len(data):
        char = data[index]
        if quote is not None:
            if char == 92:  # Backslash-escaped SQL character.
                index += 2
                continue
            if char == quote:
                if index + 1 < len(data) and data[index + 1] == quote:
                    index += 2
                    continue
                quote = None
        elif char in (39, 34):
            quote = char
        elif char == 44:
            parts.append(data[start:index])
            start = index + 1
        elif char in (40, 41):
            raise ValueError('Expected one literal row per INSERT; re-export with --skip-extended-insert.')
        index += 1
    if quote is not None:
        raise ValueError('Unterminated SQL string.')
    parts.append(data[start:])
    return parts


def uuid_value(value):
    token = value.strip()
    if token.upper() == b'NULL':
        return value
    if not (token.startswith(b"'") and token.endswith(b"'")):
        raise ValueError('UUID must be a quoted string; re-export with --skip-hex-blob.')
    result = uuid.UUID(token[1:-1].decode('ascii')).hex.encode('ascii')
    return value[:len(value) - len(value.lstrip())] + b"'" + result + b"'" + value[len(value.rstrip()):]


def convert(source, destination):
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError('Input and output must be different files.')
    uuid_columns, table = {}, None
    counts = dict(uuid_columns=0, uuid_values=0, text_defaults=0, collations=0, sandbox=0)
    # Exclusive creation prevents accidentally overwriting an earlier backup.
    with source.open('rb') as src, destination.open('xb') as dst:
        try:
            for number, line in enumerate(src, 1):
                if number == 1 and b'enable the sandbox mode' in line:
                    counts['sandbox'] += 1
                    continue
                match = CREATE.match(line)
                if match:
                    table = match[1]
                if table is not None:
                    match = UUID_COLUMN.match(line)
                    if match:
                        uuid_columns.setdefault(table, set()).add(match[2])
                        line = UUID_COLUMN.sub(rb'\1char(32)', line, count=1)
                        counts['uuid_columns'] += 1
                    line, count = TEXT_DEFAULT.subn(lambda m: m[1] + b'DEFAULT (' + m[2] + b')', line)
                    counts['text_defaults'] += count
                    line, count = COLLATION.subn(rb'\1utf8mb4_unicode_520_ci', line)
                    counts['collations'] += count
                    if line.rstrip().endswith(b';'):
                        table = None
                elif line.startswith(b'INSERT INTO '):
                    match = INSERT.match(line)
                    if not match:
                        raise ValueError('Re-export with --complete-insert --skip-extended-insert.')
                    columns = re.findall(rb'`([^`]+)`', match[2])
                    if match[1] in uuid_columns:
                        values = split_values(match[3])
                        if len(columns) != len(values):
                            raise ValueError('Column/value counts do not match.')
                        for index, column in enumerate(columns):
                            if column in uuid_columns[match[1]]:
                                values[index] = uuid_value(values[index])
                                counts['uuid_values'] += 1
                        line = line[:match.start(3)] + b','.join(values) + line[match.end(3):]
                dst.write(line)
        except Exception as error:
            raise ValueError(f'Conversion failed at input line {number}: {error}. Output is incomplete; do not import it.') from error
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('destination')
    args = parser.parse_args()
    try:
        counts = convert(args.source, args.destination)
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + '\n')
    print('Conversion finished:', counts)
    print('Import into a new empty MySQL database and verify before switching the application.')


if __name__ == '__main__':
    main()
