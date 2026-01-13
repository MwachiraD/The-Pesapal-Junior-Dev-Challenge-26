import re
from typing import Any, Dict, List, Optional

from .errors import DatabaseError


def _split_by_comma(input_text: str) -> List[str]:
    parts: List[str] = []
    current = ""
    in_string = False

    for i, ch in enumerate(input_text):
        if ch == "'" and (i == 0 or input_text[i - 1] != "\\"):
            in_string = not in_string
            current += ch
            continue

        if ch == "," and not in_string:
            parts.append(current.strip())
            current = ""
            continue

        current += ch

    tail = current.strip()
    if tail:
        parts.append(tail)

    return parts


def _parse_value(raw: str) -> Any:
    raw = raw.strip()

    # 'text'
    if len(raw) >= 2 and raw[0] == "'" and raw[-1] == "'":
        return raw[1:-1].replace("\\'", "'")

    # true/false
    if raw.lower() == "true":
        return True
    if raw.lower() == "false":
        return False

    # int
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)

    # fallback
    return raw


def _parse_where(where_raw: Optional[str]) -> List[Dict[str, Any]]:
    if not where_raw:
        return []

    parts = re.split(r"\s+AND\s+", where_raw.strip(), flags=re.IGNORECASE)
    out: List[Dict[str, Any]] = []

    for part in parts:
        part = part.strip()
        if not part:
            continue

        m = re.match(r"^(.+?)\s*=\s*(.+)$", part)
        if not m:
            raise DatabaseError(f"Unsupported WHERE clause: {part}")

        out.append({
            "column": m.group(1).strip(),
            "value": _parse_value(m.group(2).strip()),
        })

    return out


def _resolve_table_column(raw: str, default_table: str) -> Dict[str, str]:
    parts = raw.split(".", 1)
    if len(parts) == 1:
        return {"table": default_table, "column": parts[0]}
    return {"table": parts[0], "column": parts[1]}


def parse_sql(input_text: str) -> Dict[str, Any]:
    text = input_text.strip()
    text = re.sub(r";\s*$", "", text)  # allow trailing ;

    if text.lower() == ".exit":
        return {"type": "exit"}

    # CREATE TABLE users (id INT PRIMARY, name TEXT UNIQUE, active BOOL)
    m = re.match(r"^CREATE\s+TABLE\s+(\w+)\s*\((.+)\)\s*$", text, flags=re.IGNORECASE)
    if m:
        table_name = m.group(1)
        columns_raw = m.group(2)

        columns: List[Dict[str, Any]] = []
        for col_def in _split_by_comma(columns_raw):
            tokens = col_def.strip().split()
            if len(tokens) < 2:
                raise DatabaseError("Invalid column definition.")

            name = tokens[0]
            col_type = tokens[1].upper()
            constraints = [t.upper() for t in tokens[2:]]

            columns.append({
                "name": name,
                "type": col_type,
                "primaryKey": "PRIMARY" in constraints,
                "unique": "UNIQUE" in constraints,
            })

        return {"type": "create_table", "table": table_name, "columns": columns}

    # CREATE INDEX idx_name ON users (name)
    m = re.match(r"^CREATE\s+INDEX\s+(\w+)\s+ON\s+(\w+)\s*\((\w+)\)\s*$", text, flags=re.IGNORECASE)
    if m:
        return {"type": "create_index", "index": m.group(1), "table": m.group(2), "column": m.group(3)}

    # INSERT INTO users (id, name, active) VALUES (1, 'Ada', true)
    m = re.match(
        r"^INSERT\s+INTO\s+(\w+)\s*\(([^)]+)\)\s*VALUES\s*\((.+)\)\s*$",
        text,
        flags=re.IGNORECASE,
    )
    if m:
        table_name = m.group(1)
        columns = [c.strip() for c in _split_by_comma(m.group(2))]
        values = [_parse_value(v) for v in _split_by_comma(m.group(3))]

        if len(columns) != len(values):
            raise DatabaseError("INSERT column/value count mismatch.")

        return {"type": "insert", "table": table_name, "columns": columns, "values": values}

    # UPDATE users SET active = false, name = 'X' WHERE id = 1 AND active = true
    m = re.match(
        r"^UPDATE\s+(\w+)\s+SET\s+(.+?)(?:\s+WHERE\s+(.+))?\s*$",
        text,
        flags=re.IGNORECASE,
    )
    if m:
        table_name = m.group(1)
        set_raw = m.group(2)
        where_raw = m.group(3)

        set_values: Dict[str, Any] = {}
        for part in _split_by_comma(set_raw):
            if "=" not in part:
                raise DatabaseError(f"Invalid SET assignment: {part}")
            k, v = part.split("=", 1)
            set_values[k.strip()] = _parse_value(v.strip())

        return {
            "type": "update",
            "table": table_name,
            "set": set_values,
            "where": _parse_where(where_raw),
        }

    # DELETE FROM users WHERE id = 1
    m = re.match(r"^DELETE\s+FROM\s+(\w+)(?:\s+WHERE\s+(.+))?\s*$", text, flags=re.IGNORECASE)
    if m:
        return {"type": "delete", "table": m.group(1), "where": _parse_where(m.group(2))}

    # SELECT cols FROM table [JOIN ...] [WHERE ...]
    m = re.match(r"^SELECT\s+(.+?)\s+FROM\s+(\w+)(.*)$", text, flags=re.IGNORECASE)
    if m:
        cols_raw = m.group(1).strip()
        from_table = m.group(2)
        rest = m.group(3).strip()

        columns: Any
        if cols_raw == "*":
            columns = "*"
        else:
            columns = [c.strip() for c in _split_by_comma(cols_raw)]

        # JOIN form:
        # SELECT users.name, orders.total FROM users
        # JOIN orders ON users.id = orders.user_id WHERE orders.total = 42
        if re.match(r"^JOIN\b", rest, flags=re.IGNORECASE):
            jm = re.match(
                r"^JOIN\s+(\w+)\s+ON\s+([\w.]+)\s*=\s*([\w.]+)\s*(?:WHERE\s+(.+))?\s*$",
                rest,
                flags=re.IGNORECASE,
            )
            if not jm:
                raise DatabaseError("Invalid JOIN syntax.")

            right_table = jm.group(1)
            left_ref = _resolve_table_column(jm.group(2), from_table)
            right_ref = _resolve_table_column(jm.group(3), right_table)
            where = _parse_where(jm.group(4))

            return {
                "type": "join",
                "columns": columns,
                "left_table": left_ref["table"],
                "right_table": right_table,
                "left_column": left_ref["column"],
                "right_column": right_ref["column"],
                "where": where,
            }

        # Normal SELECT with optional WHERE
        where_match = re.search(r"\bWHERE\s+(.+)$", rest, flags=re.IGNORECASE)
        where = _parse_where(where_match.group(1)) if where_match else []

        return {"type": "select", "table": from_table, "columns": columns, "where": where}

    raise DatabaseError("Unsupported SQL statement.")
