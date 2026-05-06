from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_from_directory, current_app
from flask_login import login_required, current_user
from functools import wraps
from werkzeug.utils import secure_filename
from models import db, User, Assignment, Result, Notice
from datetime import datetime
import os
import uuid

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

COURSES = ["BCA", "BBA", "BSc_CS", "BSc_DS", "ALL"]


# ── Admin-only decorator ───────────────────────────────────────────────────────
def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if current_user.role != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("student.dashboard"))
        return f(*args, **kwargs)
    return decorated


# ── File helpers ───────────────────────────────────────────────────────────────
def save_upload(file):
    """Save uploaded file and return (stored_filename, original_name)"""
    original_name = secure_filename(file.filename)
    ext           = os.path.splitext(original_name)[1]
    unique_name   = f"{uuid.uuid4().hex}{ext}"
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_folder, exist_ok=True)
    file.save(os.path.join(upload_folder, unique_name))
    return unique_name, original_name


# ── Admin Dashboard ────────────────────────────────────────────────────────────
@admin_bp.route("/")
@admin_required
def dashboard():
    stats = {
        "students":    User.query.filter_by(role="student").count(),
        "assignments": Assignment.query.count(),
        "notices":     Notice.query.count(),
        "results":     Result.query.count(),
    }
    recent_notices     = Notice.query.order_by(Notice.created_at.desc()).limit(5).all()
    recent_assignments = Assignment.query.order_by(Assignment.created_at.desc()).limit(5).all()

    return render_template("admin_dashboard.html",
                           stats=stats,
                           recent_notices=recent_notices,
                           recent_assignments=recent_assignments)


# ── Manage Students ────────────────────────────────────────────────────────────
@admin_bp.route("/students", methods=["GET", "POST"])
@admin_required
def students():
    if request.method == "POST":
        roll   = request.form.get("roll_number", "").strip().upper()
        name   = request.form.get("name", "").strip()
        email  = request.form.get("email", "").strip().lower()
        course = request.form.get("course", "").strip()
        sem    = request.form.get("semester", "1").strip()
        pwd    = request.form.get("password", "").strip()

        errors = []
        if not roll:   errors.append("Roll number is required.")
        if not name:   errors.append("Name is required.")
        if not email:  errors.append("Email is required.")
        if not course: errors.append("Course is required.")
        if not sem.isdigit() or not (1 <= int(sem) <= 8):
            errors.append("Semester must be 1–8.")
        if len(pwd) < 6:
            errors.append("Password must be at least 6 characters.")
        if User.query.filter_by(roll_number=roll).first():
            errors.append(f"Roll number {roll} already exists.")
        if User.query.filter_by(email=email).first():
            errors.append(f"Email {email} already exists.")

        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            s = User(roll_number=roll, name=name, email=email,
                     course=course, semester=int(sem), role="student")
            s.set_password(pwd)
            db.session.add(s)
            db.session.commit()
            flash(f"Student {name} ({roll}) added successfully!", "success")

        return redirect(url_for("admin.students"))

    course_filter = request.args.get("course", "")
    sem_filter    = request.args.get("semester", "")

    query = User.query.filter_by(role="student")
    if course_filter:
        query = query.filter_by(course=course_filter)
    if sem_filter and sem_filter.isdigit():
        query = query.filter_by(semester=int(sem_filter))

    all_students = query.order_by(User.course, User.semester, User.name).all()

    return render_template("admin_students.html",
                           students=all_students,
                           courses=COURSES,
                           course_filter=course_filter,
                           sem_filter=sem_filter)


# ── Delete Student ─────────────────────────────────────────────────────────────
@admin_bp.route("/students/<int:uid>/delete", methods=["POST"])
@admin_required
def delete_student(uid):
    u = User.query.get_or_404(uid)
    if u.role == "admin":
        flash("Cannot delete admin accounts.", "danger")
        return redirect(url_for("admin.students"))
    db.session.delete(u)
    db.session.commit()
    flash(f"Student {u.name} deleted.", "info")
    return redirect(url_for("admin.students"))


# ── Results ────────────────────────────────────────────────────────────────────
@admin_bp.route("/results", methods=["GET", "POST"])
@admin_required
def results():
    if request.method == "POST":
        student_id = request.form.get("student_id")
        subject    = request.form.get("subject", "").strip()
        course     = request.form.get("course", "").strip()
        semester   = request.form.get("semester", "").strip()

        def _float(val):
            try:
                return float(val) if val else None
            except ValueError:
                return None

        if not all([student_id, subject, course, semester]):
            flash("Student, subject, course and semester are all required.", "danger")
            return redirect(url_for("admin.results"))

        existing = Result.query.filter_by(
            student_id=int(student_id),
            subject=subject,
            semester=int(semester)
        ).first()

        if existing:
            existing.ut1       = _float(request.form.get("ut1"))
            existing.ut2       = _float(request.form.get("ut2"))
            existing.internal1 = _float(request.form.get("internal1"))
            existing.internal2 = _float(request.form.get("internal2"))
            existing.updated_at = datetime.utcnow()
            flash("Result updated successfully.", "success")
        else:
            result = Result(
                student_id=int(student_id),
                subject=subject,
                course=course,
                semester=int(semester),
                ut1=_float(request.form.get("ut1")),
                ut2=_float(request.form.get("ut2")),
                internal1=_float(request.form.get("internal1")),
                internal2=_float(request.form.get("internal2"))
            )
            db.session.add(result)
            flash("Result saved successfully.", "success")

        db.session.commit()
        return redirect(url_for("admin.results"))

    all_students = User.query.filter_by(role="student")\
                             .order_by(User.course, User.roll_number).all()
    all_results  = Result.query.order_by(Result.semester, Result.subject).all()

    return render_template("admin_results.html",
                           students=all_students,
                           results=all_results,
                           courses=[c for c in COURSES if c != "ALL"])


@admin_bp.route("/results/<int:rid>/delete", methods=["POST"])
@admin_required
def delete_result(rid):
    r = Result.query.get_or_404(rid)
    db.session.delete(r)
    db.session.commit()
    flash("Result deleted.", "info")
    return redirect(url_for("admin.results"))


# ── Assignments — FILE REQUIRED ────────────────────────────────────────────────
@admin_bp.route("/assignments", methods=["GET", "POST"])
@admin_required
def assignments():
    if request.method == "POST":
        title       = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        course      = request.form.get("course", "").strip()
        semester    = request.form.get("semester", "").strip()
        subject     = request.form.get("subject", "").strip()
        due_str     = request.form.get("due_date", "").strip()

        # Validate required fields
        if not all([title, description, course, semester, due_str]):
            flash("Title, description, course, semester and due date are required.", "danger")
            return redirect(url_for("admin.assignments"))

        try:
            due_date = datetime.strptime(due_str, "%Y-%m-%dT%H:%M")
        except ValueError:
            flash("Invalid due date format.", "danger")
            return redirect(url_for("admin.assignments"))

        # ── FILE IS NOW REQUIRED ──────────────────────────────────────────────
        uploaded_file = request.files.get("assignment_file")

        if not uploaded_file or not uploaded_file.filename:
            flash("⚠️ Please attach a file. Assignment file is required.", "danger")
            return redirect(url_for("admin.assignments"))

        if "." not in uploaded_file.filename:
            flash("Invalid file. Please upload a valid file with an extension.", "danger")
            return redirect(url_for("admin.assignments"))

        file_path_stored, file_name_orig = save_upload(uploaded_file)

        a = Assignment(
            title=title,
            description=description,
            course=course,
            semester=int(semester) if semester.isdigit() else None,
            subject=subject,
            due_date=due_date,
            posted_by=current_user.id,
            file_path=file_path_stored,
            file_name=file_name_orig
        )
        db.session.add(a)
        db.session.commit()
        flash(f"Assignment posted with file: {file_name_orig}", "success")
        return redirect(url_for("admin.assignments"))

    all_assignments = Assignment.query.order_by(Assignment.created_at.desc()).all()

    return render_template("admin_assignments.html",
                           assignments=all_assignments,
                           courses=COURSES,
                           now=datetime.utcnow())


@admin_bp.route("/assignments/<int:aid>/delete", methods=["POST"])
@admin_required
def delete_assignment(aid):
    a = Assignment.query.get_or_404(aid)
    # Delete file from disk
    if a.file_path:
        try:
            full = os.path.join(current_app.config["UPLOAD_FOLDER"], a.file_path)
            if os.path.exists(full):
                os.remove(full)
        except Exception:
            pass
    db.session.delete(a)
    db.session.commit()
    flash("Assignment deleted.", "info")
    return redirect(url_for("admin.assignments"))


# ── Serve uploaded file ────────────────────────────────────────────────────────
@admin_bp.route("/download/<path:filename>")
@login_required
def download_file(filename):
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        filename,
        as_attachment=True
    )


# ── Notices ────────────────────────────────────────────────────────────────────
@admin_bp.route("/notices", methods=["GET", "POST"])
@admin_required
def notices():
    if request.method == "POST":
        title    = request.form.get("title", "").strip()
        body     = request.form.get("body", "").strip()
        priority = request.form.get("priority", "normal")
        target   = request.form.get("target", "ALL")
        expires  = request.form.get("expires_at", "").strip()

        if not title or not body:
            flash("Title and message are required.", "danger")
            return redirect(url_for("admin.notices"))

        expires_dt = None
        if expires:
            try:
                expires_dt = datetime.strptime(expires, "%Y-%m-%dT%H:%M")
            except ValueError:
                pass

        n = Notice(title=title, body=body, priority=priority,
                   target=target, posted_by=current_user.id, expires_at=expires_dt)
        db.session.add(n)
        db.session.commit()
        flash("Notice posted successfully.", "success")
        return redirect(url_for("admin.notices"))

    all_notices = Notice.query.order_by(Notice.created_at.desc()).all()

    return render_template("admin_notices.html",
                           notices=all_notices,
                           courses=COURSES)


@admin_bp.route("/notices/<int:nid>/delete", methods=["POST"])
@admin_required
def delete_notice(nid):
    n = Notice.query.get_or_404(nid)
    db.session.delete(n)
    db.session.commit()
    flash("Notice deleted.", "info")
    return redirect(url_for("admin.notices"))


# ── API: students by course + semester ─────────────────────────────────────────
@admin_bp.route("/api/students")
@admin_required
def api_students():
    course = request.args.get("course", "")
    sem    = request.args.get("semester", "")

    query = User.query.filter_by(role="student")
    if course:
        query = query.filter_by(course=course)
    if sem and sem.isdigit():
        query = query.filter_by(semester=int(sem))

    students = [
        {"id": u.id, "name": u.name, "roll": u.roll_number}
        for u in query.order_by(User.name).all()
    ]
    return jsonify(students)