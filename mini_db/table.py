from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set

from .errors import DatabaseError


@dataclass(frozen=True)
class Column:
    name: str
    type: str  # "INT" | "TEXT" | "BOOL"
    primary_key: bool = False
    unique: bool = False


class Table:
    def __init__(self, name: str, columns: List[Column]):
        self.name = name
        self.columns = columns

        self.rows: List[Dict[str, Any]] = []
        self.indexes: Dict[str, Dict[Any, Set[int]]] = {}

        self.primary_key: Optional[str] = next((c.name for c in columns if c.primary_key), None)
        self.unique_columns: Set[str] = {c.name for c in columns if c.unique}
        self.next_row_id = 1

    def column_names(self) -> List[str]:
        return [c.name for c in self.columns]

    def ensure_column(self, column_name: str) -> None:
        if column_name not in self.column_names():
            raise DatabaseError(f"Unknown column '{column_name}' in table '{self.name}'.")

    def _get_column(self, column_name: str) -> Column:
        for c in self.columns:
            if c.name == column_name:
                return c
        raise DatabaseError(f"Unknown column '{column_name}' in table '{self.name}'.")

    def coerce_value(self, column_name: str, value: Any) -> Any:
        col = self._get_column(column_name)

        if value is None:
            return None

        if col.type == "INT":
            try:
                return int(value)
            except (TypeError, ValueError):
                raise DatabaseError(f"Invalid INT value '{value}' for column '{column_name}'.")

        if col.type == "BOOL":
            if isinstance(value, bool):
                return value
            if isinstance(value, str) and value.lower() in ("true", "false"):
                return value.lower() == "true"
            raise DatabaseError(f"Invalid BOOL value '{value}' for column '{column_name}'.")

        if col.type == "TEXT":
            return str(value)

        raise DatabaseError(f"Unsupported column type '{col.type}'.")

    def validate_row(self, row: Dict[str, Any], *, allow_partial: bool = False) -> Dict[str, Any]:
        cleaned: Dict[str, Any] = {}

        for k, v in row.items():
            self.ensure_column(k)
            cleaned[k] = self.coerce_value(k, v)

        if not allow_partial:
            for name in self.column_names():
                if name not in cleaned:
                    cleaned[name] = None

        if self.primary_key and not allow_partial:
            if cleaned.get(self.primary_key) is None:
                raise DatabaseError(f"Primary key '{self.primary_key}' cannot be null.")

        return cleaned

    def check_constraints(self, row: Dict[str, Any], *, ignore_row_id: Optional[int] = None) -> None:
        def check_unique(col: str) -> None:
            val = row.get(col)
            if val is None:
                return

            for existing in self.rows:
                if ignore_row_id is not None and existing["__id"] == ignore_row_id:
                    continue
                if existing.get(col) == val:
                    raise DatabaseError(f"Duplicate value '{val}' for unique column '{col}'.")

        if self.primary_key:
            check_unique(self.primary_key)

        for col in self.unique_columns:
            check_unique(col)

    def _add_to_indexes(self, stored_row: Dict[str, Any]) -> None:
        for col, index_map in self.indexes.items():
            val = stored_row.get(col)
            index_map.setdefault(val, set()).add(stored_row["__id"])

    def _remove_from_indexes(self, stored_row: Dict[str, Any]) -> None:
        for col, index_map in self.indexes.items():
            val = stored_row.get(col)
            bucket = index_map.get(val)
            if not bucket:
                continue
            bucket.discard(stored_row["__id"])
            if len(bucket) == 0:
                index_map.pop(val, None)

    def create_index(self, column_name: str) -> None:
        self.ensure_column(column_name)
        index_map: Dict[Any, Set[int]] = {}
        for row in self.rows:
            val = row.get(column_name)
            index_map.setdefault(val, set()).add(row["__id"])
        self.indexes[column_name] = index_map

    def insert(self, row: Dict[str, Any]) -> Dict[str, Any]:
        cleaned = self.validate_row(row)
        self.check_constraints(cleaned)

        stored = {"__id": self.next_row_id, **cleaned}
        self.next_row_id += 1

        self.rows.append(stored)
        self._add_to_indexes(stored)
        return stored

    def select(self, columns: Any, predicate) -> List[Dict[str, Any]]:
        if columns == "*":
            col_list = self.column_names()
        else:
            col_list = list(columns)
            for c in col_list:
                self.ensure_column(c)

        results: List[Dict[str, Any]] = []
        for row in self.rows:
            if not predicate(row):
                continue
            results.append({c: row.get(c) for c in col_list})
        return results

    def update(self, set_values: Dict[str, Any], predicate) -> int:
        updates = self.validate_row(set_values, allow_partial=True)
        updated = 0

        for row in self.rows:
            if not predicate(row):
                continue

            next_row = {**row, **updates}
            self.check_constraints(next_row, ignore_row_id=row["__id"])

            self._remove_from_indexes(row)
            row.update(updates)
            self._add_to_indexes(row)
            updated += 1

        return updated

    def delete(self, predicate) -> int:
        remaining = []
        removed = 0

        for row in self.rows:
            if predicate(row):
                self._remove_from_indexes(row)
                removed += 1
            else:
                remaining.append(row)

        self.rows = remaining
        return removed

    def find_by_index(self, column_name: str, value: Any) -> Optional[List[Dict[str, Any]]]:
        index = self.indexes.get(column_name)
        if not index:
            return None
        ids = index.get(value)
        if not ids:
            return []
        return [row for row in self.rows if row["__id"] in ids]
