from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from flask_bcrypt import Bcrypt
from datetime import datetime

db = SQLAlchemy()
bcrypt = Bcrypt()


# ── User ──────────────────────────────────────────────────────────────────────
class User(UserMixin, db.Model):
    __tablename__ = "users"

    id           = db.Column(db.Integer, primary_key=True)
    roll_number  = db.Column(db.String(20),  unique=True, nullable=False)
    name         = db.Column(db.String(100), nullable=False)
    email        = db.Column(db.String(120), unique=True, nullable=False)
    password     = db.Column(db.String(200), nullable=False)
    role         = db.Column(db.String(10),  nullable=False, default="student")  # student | admin
    course       = db.Column(db.String(20),  nullable=True)   # BCA | BBA | BSc_CS | BSc_DS
    semester     = db.Column(db.Integer,     nullable=True)   # 1-8
    is_active    = db.Column(db.Boolean,     default=True)
    created_at   = db.Column(db.DateTime,    default=datetime.utcnow)

    # Relationships
    results      = db.relationship("Result",     backref="student", lazy=True)
    submissions  = db.relationship("Submission", backref="student", lazy=True)

    def set_password(self, raw):
        self.password = bcrypt.generate_password_hash(raw).decode("utf-8")

    def check_password(self, raw):
        return bcrypt.check_password_hash(self.password, raw)

    def __repr__(self):
        return f"<User {self.roll_number} ({self.role})>"


# ── Assignment ────────────────────────────────────────────────────────────────
class Assignment(db.Model):
    __tablename__ = "assignments"

    id           = db.Column(db.Integer, primary_key=True)
    title        = db.Column(db.String(200), nullable=False)
    description  = db.Column(db.Text,        nullable=False)
    course       = db.Column(db.String(20),  nullable=False)   # BCA | BBA | BSc_CS | BSc_DS | ALL
    semester     = db.Column(db.Integer,     nullable=True)
    subject      = db.Column(db.String(100), nullable=True)
    due_date     = db.Column(db.DateTime,    nullable=False)
    posted_by    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at   = db.Column(db.DateTime,    default=datetime.utcnow)

    # ── File attachment ───────────────────────────────────────────────────────
    file_path    = db.Column(db.String(300), nullable=True)   # stored path on server
    file_name    = db.Column(db.String(200), nullable=True)   # original filename shown to user

    submissions  = db.relationship("Submission", backref="assignment", lazy=True)

    @property
    def is_overdue(self):
        return datetime.utcnow() > self.due_date

    @property
    def has_file(self):
        return self.file_path is not None and self.file_path != ""

    def __repr__(self):
        return f"<Assignment {self.title} [{self.course}]>"


# ── Submission ────────────────────────────────────────────────────────────────
class Submission(db.Model):
    __tablename__ = "submissions"

    id            = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("assignments.id"), nullable=False)
    student_id    = db.Column(db.Integer, db.ForeignKey("users.id"),       nullable=False)
    submitted_at  = db.Column(db.DateTime, default=datetime.utcnow)
    note          = db.Column(db.Text, nullable=True)

    __table_args__ = (
        db.UniqueConstraint("assignment_id", "student_id", name="unique_submission"),
    )


# ── Result ────────────────────────────────────────────────────────────────────
class Result(db.Model):
    __tablename__ = "results"

    id         = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    subject    = db.Column(db.String(100), nullable=False)
    course     = db.Column(db.String(20),  nullable=False)
    semester   = db.Column(db.Integer,     nullable=False)

    # 4 exam types
    ut1        = db.Column(db.Float, nullable=True)   # Unit Test 1  (max 20)
    ut2        = db.Column(db.Float, nullable=True)   # Unit Test 2  (max 20)
    internal1  = db.Column(db.Float, nullable=True)   # Internal 1   (max 40)
    internal2  = db.Column(db.Float, nullable=True)   # Internal 2   (max 40)

    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("student_id", "subject", "semester", name="unique_result"),
    )

    @property
    def total(self):
        scores = [s for s in [self.ut1, self.ut2, self.internal1, self.internal2] if s is not None]
        return round(sum(scores), 2) if scores else None

    def __repr__(self):
        return f"<Result {self.subject} Sem{self.semester} — {self.student_id}>"


# ── Notice ────────────────────────────────────────────────────────────────────
class Notice(db.Model):
    __tablename__ = "notices"

    id         = db.Column(db.Integer, primary_key=True)
    title      = db.Column(db.String(200), nullable=False)
    body       = db.Column(db.Text,        nullable=False)
    priority   = db.Column(db.String(10),  default="normal")  # normal | urgent | info
    target     = db.Column(db.String(20),  default="ALL")      # ALL | BCA | BBA | BSc_CS | BSc_DS
    posted_by  = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True)

    @property
    def is_active(self):
        if self.expires_at is None:
            return True
        return datetime.utcnow() < self.expires_at

    def __repr__(self):
        return f"<Notice {self.title} [{self.priority}]>"