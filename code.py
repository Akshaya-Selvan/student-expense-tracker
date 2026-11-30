
from flask import Flask, render_template, request, redirect, session, flash
import sqlite3
import os
from datetime import date
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-key-change-before-deployment")
DB = "expenses.db"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db

def setup():
    db = connect()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS categories(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL
    );
    CREATE TABLE IF NOT EXISTS expenses(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        amount REAL NOT NULL,
        description TEXT NOT NULL,
        expense_date TEXT NOT NULL,
        category_id INTEGER NOT NULL REFERENCES categories(id)
    );
    CREATE TABLE IF NOT EXISTS budgets(
        month INTEGER, year INTEGER, amount REAL NOT NULL,
        PRIMARY KEY(month, year)
    );
    """)
    for name in ["Food", "Transportation", "Books", "Stationery",
                 "Subscriptions", "Online Learning", "Other"]:
        db.execute("INSERT OR IGNORE INTO categories(name) VALUES(?)", (name,))
    today = date.today()
    db.execute("INSERT OR IGNORE INTO budgets VALUES(?,?,?)",
               (today.month, today.year, 2000))
    db.commit()
    db.close()

def current_budget(db):
    today = date.today()
    row = db.execute("SELECT amount FROM budgets WHERE month=? AND year=?",
                     (today.month, today.year)).fetchone()
    return row["amount"] if row else 2000

@app.route("/")
def home():
    db = connect()
    today = date.today()
    expenses = db.execute("""
        SELECT e.*, c.name AS category_name
        FROM expenses e JOIN categories c ON e.category_id=c.id
        ORDER BY e.expense_date DESC, e.id DESC
    """).fetchall()
    categories = db.execute("SELECT * FROM categories ORDER BY name").fetchall()
    daily = db.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE expense_date=?",
                       (today.isoformat(),)).fetchone()[0]
    monthly = db.execute("""
        SELECT COALESCE(SUM(amount),0) FROM expenses
        WHERE strftime('%m',expense_date)=? AND strftime('%Y',expense_date)=?
    """, (today.strftime("%m"), str(today.year))).fetchone()[0]
    reports = db.execute("""
        SELECT c.name, SUM(e.amount) AS total FROM expenses e
        JOIN categories c ON c.id=e.category_id
        WHERE strftime('%m',e.expense_date)=? AND strftime('%Y',e.expense_date)=?
        GROUP BY c.id ORDER BY total DESC
    """, (today.strftime("%m"), str(today.year))).fetchall()
    budget = current_budget(db)
    db.close()
    return render_template("index.html", expenses=expenses,
        categories=categories, today=today, daily_total=daily,
        monthly_total=monthly, budget=budget,
        remaining=budget-monthly, category_totals=reports)

@app.route("/add", methods=["POST"])
def add():
    try:
        amount = float(request.form["amount"])
        description = request.form["description"].strip()
        category = int(request.form["category"])
        day = date.fromisoformat(request.form["date"])
        if amount <= 0 or not description:
            raise ValueError
        db = connect()
        db.execute("""INSERT INTO expenses
            (amount,description,expense_date,category_id) VALUES(?,?,?,?)""",
            (amount, description, day.isoformat(), category))
        db.commit()
        db.close()
        flash("Expense added!", "success")
    except (ValueError, KeyError, sqlite3.IntegrityError):
        flash("Please enter valid expense details.", "error")
    return redirect("/")

@app.route("/edit/<int:id>", methods=["POST"])
def edit(id):
    try:
        amount = float(request.form["amount"])
        description = request.form["description"].strip()
        category = int(request.form["category"])
        day = date.fromisoformat(request.form["date"])
        if amount <= 0 or not description:
            raise ValueError
        db = connect()
        db.execute("""UPDATE expenses SET amount=?, description=?,
            category_id=?, expense_date=? WHERE id=?""",
            (amount, description, category, day.isoformat(), id))
        db.commit()
        db.close()
        flash("Expense updated!", "success")
    except (ValueError, KeyError, sqlite3.IntegrityError):
        flash("Invalid expense details.", "error")
    return redirect("/")

@app.route("/delete/<int:id>", methods=["POST"])
def delete(id):
    db = connect()
    db.execute("DELETE FROM expenses WHERE id=?", (id,))
    db.commit()
    db.close()
    flash("Expense deleted!", "success")
    return redirect("/")

@app.route("/budget", methods=["POST"])
def budget():
    try:
        amount = float(request.form["budget"])
        if amount <= 0:
            raise ValueError
        today = date.today()
        db = connect()
        db.execute("""INSERT INTO budgets VALUES(?,?,?)
            ON CONFLICT(month,year) DO UPDATE SET amount=excluded.amount""",
            (today.month, today.year, amount))
        db.commit()
        db.close()
        flash("Budget updated!", "success")
    except (ValueError, KeyError):
        flash("Enter a valid budget.", "error")
    return redirect("/")

@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect("/admin")
        flash("Incorrect password.", "error")
    return render_template("login.html")

@app.route("/admin")
def admin():
    if not session.get("admin"):
        return redirect("/admin/login")
    db = connect()
    total = db.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
    spending = db.execute("SELECT COALESCE(SUM(amount),0) FROM expenses").fetchone()[0]
    categories = db.execute("""
        SELECT c.name, COUNT(e.id) AS count FROM categories c
        LEFT JOIN expenses e ON c.id=e.category_id GROUP BY c.id
    """).fetchall()
    reports = db.execute("""
        SELECT c.name, COALESCE(SUM(e.amount),0) AS total
        FROM categories c LEFT JOIN expenses e ON c.id=e.category_id
        GROUP BY c.id ORDER BY total DESC
    """).fetchall()
    db.close()
    return render_template("admin.html", total=total,
                           spending=spending, categories=categories,
                           reports=reports)

@app.route("/admin/category", methods=["POST"])
def category():
    if not session.get("admin"):
        return redirect("/admin/login")
    name = request.form.get("name", "").strip()
    if name:
        db = connect()
        try:
            db.execute("INSERT INTO categories(name) VALUES(?)", (name,))
            db.commit()
            flash("Category added!", "success")
        except sqlite3.IntegrityError:
            flash("Category already exists.", "error")
        db.close()
    return redirect("/admin")

@app.route("/admin/logout")
def logout():
    session.pop("admin", None)
    return redirect("/")

if __name__ == "__main__":
    setup()
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
