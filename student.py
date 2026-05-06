from flask import Blueprint, render_template, jsonify, redirect, url_for, send_from_directory, current_app
from flask_login import login_required, current_user
from models import db, Assignment, Result, Notice, Submission
from datetime import datetime

student = Blueprint("student", __name__)


# ── Dashboard ──────────────────────────────────────────────────────────────────
@student.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))

    submitted_ids = [s.assignment_id for s in
                     Submission.query.filter_by(student_id=current_user.id).all()]

    assignments = Assignment.query.filter(
        (Assignment.course == current_user.course) | (Assignment.course == "ALL"),
        Assignment.semester == current_user.semester,
        Assignment.due_date >= datetime.utcnow()
    ).order_by(Assignment.due_date.asc()).limit(5).all()

    assignments = [a for a in assignments if a.id not in submitted_ids]

    notices = Notice.query.filter(
        (Notice.target == "ALL") | (Notice.target == current_user.course),
        (Notice.expires_at == None) | (Notice.expires_at > datetime.utcnow())
    ).order_by(Notice.created_at.desc()).limit(5).all()

    results = Result.query.filter_by(
        student_id=current_user.id,
        semester=current_user.semester
    ).all()

    return render_template("dashboard.html",
                           assignments=assignments,
                           notices=notices,
                           results=results)


# ── My Results ─────────────────────────────────────────────────────────────────
@student.route("/results")
@login_required
def results():
    if current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))

    all_results = Result.query.filter_by(student_id=current_user.id)\
                              .order_by(Result.semester, Result.subject).all()

    by_sem = {}
    for r in all_results:
        by_sem.setdefault(r.semester, []).append(r)

    return render_template("results.html", by_sem=by_sem)


# ── My Assignments ─────────────────────────────────────────────────────────────
@student.route("/assignments")
@login_required
def assignments():
    if current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))

    all_assignments = Assignment.query.filter(
        (Assignment.course == current_user.course) | (Assignment.course == "ALL"),
        Assignment.semester == current_user.semester
    ).order_by(Assignment.due_date.asc()).all()

    return render_template("assignments.html",
                           assignments=all_assignments,
                           now=datetime.utcnow())


# ── Download Assignment File ───────────────────────────────────────────────────
@student.route("/assignments/<int:aid>/download")
@login_required
def download_assignment(aid):
    a = Assignment.query.get_or_404(aid)
    if not a.has_file:
        return "No file attached", 404
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        a.file_path,
        as_attachment=True,
        download_name=a.file_name
    )


# ── Notices (logged-in students) ───────────────────────────────────────────────
@student.route("/notices")
@login_required
def notices():
    all_notices = Notice.query.filter(
        (Notice.target == "ALL") | (Notice.target == current_user.course),
        (Notice.expires_at == None) | (Notice.expires_at > datetime.utcnow())
    ).order_by(Notice.created_at.desc()).all()

    return render_template("notices.html", notices=all_notices)


# ── Visitor: public notices (NO login needed) ──────────────────────────────────
@student.route("/public/notices")
def public_notices():
    all_notices = Notice.query.filter(
        (Notice.expires_at == None) | (Notice.expires_at > datetime.utcnow())
    ).order_by(Notice.created_at.desc()).all()
    return render_template("visitor_notices.html", notices=all_notices)


# ── Visitor chatbot page (NO login needed) ─────────────────────────────────────
@student.route("/chatbot-visitor")
def chatbot_visitor():
    if current_user.is_authenticated:
        return redirect(url_for("chatbot"))
    return render_template("index.html")


# ── API: My Results — returns structured JSON for rich chatbot display ─────────
@student.route("/api/my-results")
@login_required
def api_my_results():
    all_results = Result.query.filter_by(
        student_id=current_user.id,
        semester=current_user.semester
    ).all()

    if not all_results:
        return jsonify({
            "semester": current_user.semester,
            "results": []
        })

    results_data = []
    for r in all_results:
        results_data.append({
            "subject":   r.subject,
            "ut1":       r.ut1,
            "ut2":       r.ut2,
            "internal1": r.internal1,
            "internal2": r.internal2,
            "total":     r.total
        })

    return jsonify({
        "semester": current_user.semester,
        "results":  results_data
    })


# ── API: My Assignments — returns structured JSON for rich chatbot display ─────
@student.route("/api/my-assignments")
@login_required
def api_my_assignments():
    now = datetime.utcnow()

    all_assignments = Assignment.query.filter(
        (Assignment.course == current_user.course) | (Assignment.course == "ALL"),
        Assignment.semester == current_user.semester
    ).order_by(Assignment.due_date.asc()).all()

    assignments_data = []
    for a in all_assignments:
        assignments_data.append({
            "id":       a.id,
            "title":    a.title,
            "subject":  a.subject or a.course,
            "course":   a.course,
            "due_date": a.due_date.strftime("%d %b %Y, %I:%M %p"),
            "has_file": a.has_file,
            "file_name": a.file_name,
            "overdue":  a.due_date < now
        })

    return jsonify({
        "semester":    current_user.semester,
        "assignments": assignments_data
    })


# ── API: My Notices — returns structured JSON for rich chatbot display ─────────
@student.route("/api/my-notices")
@login_required
def api_my_notices():
    all_notices = Notice.query.filter(
        (Notice.target == "ALL") | (Notice.target == current_user.course),
        (Notice.expires_at == None) | (Notice.expires_at > datetime.utcnow())
    ).order_by(Notice.created_at.desc()).limit(5).all()

    notices_data = []
    for n in all_notices:
        notices_data.append({
            "title":    n.title,
            "body":     n.body,
            "priority": n.priority,
            "target":   n.target,
            "date":     n.created_at.strftime("%d %b %Y")
        })

    return jsonify({
        "notices": notices_data
    })


# ── API: Public notices for visitor chatbot (NO login) ────────────────────────
@student.route("/api/public-notices")
def api_public_notices():
    all_notices = Notice.query.filter(
        (Notice.expires_at == None) | (Notice.expires_at > datetime.utcnow())
    ).order_by(Notice.created_at.desc()).limit(5).all()

    notices_data = []
    for n in all_notices:
        notices_data.append({
            "title":    n.title,
            "body":     n.body,
            "priority": n.priority,
            "target":   n.target,
            "date":     n.created_at.strftime("%d %b %Y")
        })

    return jsonify({
        "notices": notices_data
    })