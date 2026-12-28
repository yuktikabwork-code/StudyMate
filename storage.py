"""Local SQLite repository. No external services or API keys."""
from pathlib import Path
import sqlite3
from contextlib import contextmanager
import os
DB_PATH=Path(os.environ.get("STUDYMATE_DB", str(Path(__file__).parent / "data" / "studymate.db")))

@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB_PATH,timeout=10)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db: yield db
    finally: db.close()

def init():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS topics(id INTEGER PRIMARY KEY, subject TEXT NOT NULL, name TEXT NOT NULL,
        difficulty INTEGER NOT NULL CHECK(difficulty BETWEEN 1 AND 5), exam_date TEXT, UNIQUE(subject,name));
        CREATE TABLE IF NOT EXISTS plan(id INTEGER PRIMARY KEY, day TEXT NOT NULL, slot INTEGER NOT NULL,
        topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE, minutes INTEGER NOT NULL CHECK(minutes>0),
        action TEXT NOT NULL, completed INTEGER NOT NULL DEFAULT 0, UNIQUE(day,slot));
        CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
        day TEXT NOT NULL, minutes INTEGER NOT NULL CHECK(minutes>=0), score REAL CHECK(score BETWEEN 0 AND 100),
        notes TEXT NOT NULL DEFAULT '', plan_id INTEGER UNIQUE REFERENCES plan(id) ON DELETE SET NULL);
        """)

def query(sql, args=()):
    with connect() as db: return [dict(r) for r in db.execute(sql,args)]

def topics(): return query("SELECT * FROM topics ORDER BY subject,name")
def logs(): return query("SELECT l.*, t.subject,t.name FROM logs l JOIN topics t ON t.id=l.topic_id ORDER BY day,id")
def plans(): return query("SELECT p.*,t.subject,t.name FROM plan p JOIN topics t ON p.topic_id=t.id ORDER BY day,slot")
def add_topic(subject,name,difficulty,exam_date=None):
    subject,name=subject.strip(),name.strip()
    if not subject or not name: raise ValueError("Enter both subject and topic.")
    with connect() as db:
        db.execute("INSERT INTO topics(subject,name,difficulty,exam_date) VALUES(?,?,?,?)",(subject,name,difficulty,exam_date))
def update_topic(id,subject,name,difficulty,exam_date):
    if not subject.strip() or not name.strip(): raise ValueError("Enter both subject and topic.")
    with connect() as db:
        db.execute("UPDATE topics SET subject=?,name=?,difficulty=?,exam_date=? WHERE id=?",(subject.strip(),name.strip(),difficulty,exam_date,id))
def delete_topic(id):
    with connect() as db: db.execute("DELETE FROM topics WHERE id=?",(id,))
def replace_plan(rows,start,end):
    with connect() as db:
        db.execute("DELETE FROM plan WHERE completed=0 AND day BETWEEN ? AND ?",(start,end))
        # Keep completed sessions and count them against the daily budget before generation.
        for r in rows:
            slot=db.execute("SELECT COALESCE(MAX(slot),0)+1 FROM plan WHERE day=?",(r["day"],)).fetchone()[0]
            db.execute("INSERT INTO plan(day,slot,topic_id,minutes,action) VALUES(?,?,?,?,?)",(r["day"],slot,r["topic_id"],r["minutes"],r["action"]))
def record(topic_id,day,minutes,score=None,notes=""):
    if minutes==0 and score is None: raise ValueError("Enter study minutes or a quiz score.")
    with connect() as db:
        db.execute("INSERT INTO logs(topic_id,day,minutes,score,notes) VALUES(?,?,?,?,?)",(topic_id,day,minutes,score,notes))
def complete(plan_id,day,minutes,score=None,notes=""):
    if minutes==0 and score is None: raise ValueError("Enter study minutes or a quiz score.")
    with connect() as db:
        p=db.execute("SELECT * FROM plan WHERE id=? AND completed=0",(plan_id,)).fetchone()
        if not p: return False
        db.execute("INSERT INTO logs(topic_id,day,minutes,score,notes,plan_id) VALUES(?,?,?,?,?,?)",(p["topic_id"],day,minutes,score,notes,plan_id))
        db.execute("UPDATE plan SET completed=1 WHERE id=?",(plan_id,))
        return True
def delete_log(id):
    with connect() as db:
        row=db.execute("SELECT plan_id FROM logs WHERE id=?",(id,)).fetchone()
        if row and row["plan_id"]: db.execute("UPDATE plan SET completed=0 WHERE id=?",(row["plan_id"],))
        db.execute("DELETE FROM logs WHERE id=?",(id,))
