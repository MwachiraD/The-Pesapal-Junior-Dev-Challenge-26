from flask import Flask, jsonify, request, render_template

from mini_db.database import Database
from mini_db.errors import DatabaseError

app = Flask(__name__)

db = Database()
db.create_table("tasks", [
    {"name": "id", "type": "INT", "primaryKey": True},
    {"name": "title", "type": "TEXT", "unique": True},
    {"name": "done", "type": "BOOL"},
])
db.create_index("tasks", "title")

next_task_id = 1


@app.errorhandler(DatabaseError)
def handle_db_error(err: DatabaseError):
    print("DatabaseError:", str(err))
    return jsonify({"error": str(err)}), 400


@app.get("/api/tasks")
def list_tasks():
    tasks = db.select("tasks", ["id", "title", "done"], [])
    return jsonify({"tasks": tasks})


@app.post("/api/tasks")
def create_task():
    global next_task_id
    data = request.get_json(force=True) or {}

    task = db.insert("tasks", {
        "id": next_task_id,
        "title": data.get("title"),
        "done": bool(data.get("done", False)),
    })
    next_task_id += 1

    return jsonify({"task": task}), 201


@app.put("/api/tasks/<int:task_id>")
def update_task(task_id: int):
    data = request.get_json(force=True) or {}

    print("PUT /api/tasks/", task_id, "payload:", data)

    updated = db.update("tasks", {
        "title": data.get("title"),
        "done": bool(data.get("done")),   # ✅ force True/False
    }, where=[{"column": "id", "value": task_id}])

    print("updated rows:", updated)

    rows = db.select("tasks", ["id", "title", "done"], [{"column": "id", "value": task_id}])
    print("after update row:", rows)

    if not rows:
        return jsonify({"error": "Task not found"}), 404

    return jsonify({"task": rows[0]})



@app.delete("/api/tasks/<int:task_id>")
def delete_task(task_id: int):
    removed = db.delete("tasks", [{"column": "id", "value": task_id}])
    if removed == 0:
        return jsonify({"error": "Task not found"}), 404
    return jsonify({"ok": True})

@app.get("/")
def home():
    return render_template("index.html")

if __name__ == "__main__":
    app.run(debug=True)
