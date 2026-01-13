from __future__ import annotations

from typing import Any, Dict, List

from .errors import DatabaseError
from .table import Column, Table


class Database:
    def __init__(self):
        self.tables: Dict[str, Table] = {}

    def create_table(self, name: str, columns: List[Dict[str, Any]]) -> None:
        if name in self.tables:
            raise DatabaseError(f"Table '{name}' already exists.")

        normalized = []
        for c in columns:
            normalized.append(
                Column(
                    name=c["name"],
                    type=str(c["type"]).upper(),
                    primary_key=bool(c.get("primaryKey") or c.get("primary_key")),
                    unique=bool(c.get("unique")),
                )
            )

        self.tables[name] = Table(name, normalized)

    def table(self, name: str) -> Table:
        if name not in self.tables:
            raise DatabaseError(f"Table '{name}' does not exist.")
        return self.tables[name]

    def create_index(self, table_name: str, column_name: str) -> None:
        self.table(table_name).create_index(column_name)

    def insert(self, table_name: str, row: Dict[str, Any]) -> Dict[str, Any]:
        return self.table(table_name).insert(row)

    def select(self, table_name: str, columns: Any, where: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        table = self.table(table_name)
        predicate = self._build_predicate(table, where)
        return table.select(columns, predicate)

    def update(self, table_name: str, set_values: Dict[str, Any], where: List[Dict[str, Any]]) -> int:
        table = self.table(table_name)
        predicate = self._build_predicate(table, where)
        return table.update(set_values, predicate)

    def delete(self, table_name: str, where: List[Dict[str, Any]]) -> int:
        table = self.table(table_name)
        predicate = self._build_predicate(table, where)
        return table.delete(predicate)

    def join(
        self,
        *,
        left_table: str,
        right_table: str,
        left_column: str,
        right_column: str,
        columns: Any,
        where: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        left = self.table(left_table)
        right = self.table(right_table)

        left.ensure_column(left_column)
        right.ensure_column(right_column)

        joined_pairs = []

        # If right side has an index on the join column, use it
        right_index = right.indexes.get(right_column)

        for lrow in left.rows:
            match_val = lrow.get(left_column)

            if right_index:
                ids = right_index.get(match_val, set())
                rrows = [r for r in right.rows if r["__id"] in ids]
            else:
                rrows = [r for r in right.rows if r.get(right_column) == match_val]

            for rrow in rrows:
                joined_pairs.append({left_table: lrow, right_table: rrow})

        predicate = self._build_join_predicate(where, left_table, right_table)

        # Projection
        if columns == "*":
            out = []
            for pair in filter(predicate, joined_pairs):
                out.append({**pair[left_table], **pair[right_table]})
            return out

        selection = list(columns)
        out = []
        for pair in filter(predicate, joined_pairs):
            entry = {}
            for colref in selection:
                tname, cname = colref.split(".", 1)
                if tname not in pair:
                    raise DatabaseError(f"Unknown table alias '{tname}' in select.")
                entry[colref] = pair[tname].get(cname)
            out.append(entry)
        return out

    def _build_predicate(self, table: Table, where: List[Dict[str, Any]]):
        if not where:
            return lambda row: True

        def pred(row):
            for cond in where:
                col = cond["column"]
                table.ensure_column(col)
                val = table.coerce_value(col, cond["value"])
                if row.get(col) != val:
                    return False
            return True

        return pred

    def _build_join_predicate(self, where: List[Dict[str, Any]], left_name: str, right_name: str):
        if not where:
            return lambda pair: True

        left = self.table(left_name)
        right = self.table(right_name)

        def pred(pair):
            for cond in where:
                if "." not in cond["column"]:
                    raise DatabaseError("JOIN WHERE must use table-qualified columns like users.id")

                tname, cname = cond["column"].split(".", 1)

                if tname == left_name:
                    table = left
                elif tname == right_name:
                    table = right
                else:
                    raise DatabaseError(f"Unknown table '{tname}' in where clause.")

                table.ensure_column(cname)
                val = table.coerce_value(cname, cond["value"])

                if pair[tname].get(cname) != val:
                    return False
            return True

        return pred
