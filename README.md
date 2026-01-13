Pesapal JDEV26 – Mini RDBMS (Python)

This project is a small relational database management system (RDBMS) implemented from scratch in Python as part of the Pesapal Junior Developer Challenge 2026.

The goal of the challenge was not to build a production-grade database, but to demonstrate clear thinking, understanding of core database concepts, and the ability to design and debug a working system end-to-end.

The result is a minimal but functional database engine with a SQL-like interface, an interactive REPL, and a small web application that performs real CRUD operations against the custom database.

What this project implements:

The core database features include an in-memory storage engine, tables with typed columns (INT, TEXT, BOOL), schema validation, primary key enforcement, unique constraints, full CRUD operations (INSERT, SELECT, UPDATE, DELETE), basic hash indexing via CREATE INDEX, simple INNER JOIN support using JOIN … ON, and WHERE clauses with equality conditions combined using AND.

The project exposes two interfaces: an interactive SQL-like REPL, and a Flask web API with a small HTML frontend demonstrating CRUD operations backed by the custom database.

Project structure:

The mini_db package contains the database engine itself. errors.py defines custom database exceptions. table.py handles table storage, column typing, constraints, indexing, and row-level operations. database.py manages table registration and join logic. parser.py implements a minimal SQL-like parser. repl.py provides the interactive REPL.

The web_demo directory contains app.py, which implements a Flask API and server, and templates/index.html, which provides a simple task board UI that interacts with the API. A tests directory is included as an optional location for tests.

Supported SQL in the REPL:

The SQL supported by the REPL is intentionally limited and focused on clarity.

Table creation is done using statements such as:
CREATE TABLE users (id INT PRIMARY, name TEXT UNIQUE, active BOOL)

Indexes can be created using:
CREATE INDEX idx_name ON users (name)

Rows are inserted using:
INSERT INTO users (id, name, active) VALUES (1, 'Ada', true)

Selection queries include:
SELECT * FROM users
SELECT name FROM users WHERE active = true
SELECT id, name FROM users WHERE id = 2 AND active = false

Updates are supported using:
UPDATE users SET active = false WHERE id = 1

Deletion is supported using:
DELETE FROM users WHERE id = 1

Joins are supported using a simple INNER JOIN syntax, for example:
SELECT users.name, orders.total FROM users JOIN orders ON users.id = orders.user_id WHERE orders.total = 42

The REPL can be exited by typing:
.exit

Running the project on Windows using VS Code:

First, create and activate a virtual environment using:
py -m venv .venv
and then:
..venv\Scripts\activate

Install dependencies using:
pip install flask

Running the SQL REPL:

From the project root directory, run:
py -m mini_db.repl

This will start an interactive prompt. The database is in-memory, so tables and data must be recreated each time the REPL is started.

Running the web demo:

From the project root directory, run:
py -m web_demo.app

Then open http://127.0.0.1:5000/
 in a browser. The web app demonstrates creating, updating, and deleting tasks, with all operations backed by the custom database engine.

Design notes:

The storage model is deliberately simple. Each table stores rows as Python dictionaries, and all data is kept in memory for clarity and ease of reasoning.

Primary key and unique constraints are enforced during insert and update operations. Constraint violations raise explicit database errors.

Indexes are implemented as hash maps mapping values to sets of row identifiers. These indexes are used to speed up lookups and joins when available.

Joins are implemented as a simple nested loop join, with optional index acceleration when an index exists on the right-hand join column.

Limitations are intentional. The database does not implement persistence, transactions, aggregates, ordering, grouping, or subqueries. WHERE clauses support equality only, combined using AND. These limitations keep the implementation focused and understandable.

Use of AI tools:

AI tools were used to assist with exploration and boilerplate. All architecture decisions, integration work, debugging, and final implementation were done manually and are understood end-to-end.

Closing note:

This project is not intended to compete with real-world databases. It is a learning-focused implementation designed to demonstrate understanding of relational database fundamentals, incremental system design, debugging of stateful systems, and clear separation of concerns between parsing, execution, and storage.

Thank you for reviewing.