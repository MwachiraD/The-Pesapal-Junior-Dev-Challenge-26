from mini_db.database import Database
from mini_db.errors import DatabaseError
from mini_db.parser import parse_sql


def _print_rows(rows):
    if not rows:
        print("(no rows)")
        return
    for r in rows:
        print(r)


def main():
    db = Database()
    print("MiniRDBMS REPL (type .exit to quit)")

    while True:
        try:
            raw = input("sql> ").strip()
            if not raw:
                continue

            command = parse_sql(raw)

            if command["type"] == "exit":
                print("Goodbye.")
                return

            if command["type"] == "create_table":
                db.create_table(command["table"], command["columns"])
                print(f"Table '{command['table']}' created.")
                continue

            if command["type"] == "create_index":
                db.create_index(command["table"], command["column"])
                print(f"Index created on {command['table']}.{command['column']}.")
                continue

            if command["type"] == "insert":
                row = {}
                for i, col in enumerate(command["columns"]):
                    row[col] = command["values"][i]

                stored = db.insert(command["table"], row)
                stored_public = {k: v for k, v in stored.items() if k != "__id"}
                print("Row inserted:", stored_public)
                continue

            if command["type"] == "select":
                rows = db.select(command["table"], command["columns"], command["where"])
                _print_rows(rows)
                continue

            if command["type"] == "update":
                n = db.update(command["table"], command["set"], command["where"])
                print(f"{n} row(s) updated.")
                continue

            if command["type"] == "delete":
                n = db.delete(command["table"], command["where"])
                print(f"{n} row(s) deleted.")
                continue

            if command["type"] == "join":
                rows = db.join(
                    left_table=command["left_table"],
                    right_table=command["right_table"],
                    left_column=command["left_column"],
                    right_column=command["right_column"],
                    columns=command["columns"],
                    where=command["where"],
                )
                _print_rows(rows)
                continue

            print("Parsed command:", command)

        except DatabaseError as e:
            print("Error:", e)
        except KeyboardInterrupt:
            print("\nGoodbye.")
            return


if __name__ == "__main__":
    main()
