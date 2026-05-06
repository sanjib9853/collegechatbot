from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from models import db, User

auth = Blueprint("auth", __name__)


# ── Unified Login (Student + Admin from one page) ──────────────────────────────
@auth.route("/login", methods=["GET", "POST"])
def login():
    # Already logged in — redirect appropriately
    if current_user.is_authenticated:
        if current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("student.dashboard"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        pwd        = request.form.get("password", "")
        remember   = bool(request.form.get("remember"))
        role       = request.form.get("role", "student")  # 'student' or 'admin'

        # Look up user by roll number or email
        user = (
            User.query.filter_by(roll_number=identifier.upper()).first() or
            User.query.filter_by(email=identifier.lower()).first()
        )

        # ── Validate ───────────────────────────────────────────────────────────
        if not user or not user.check_password(pwd) or not user.is_active:
            flash("Invalid credentials. Please check your ID and password.", "danger")
            return render_template("login.html", selected_role=role)

        if user.role != role:
            # User exists but wrong role selected
            if role == "admin":
                flash("This account is not an admin account. Please login as Student.", "danger")
            else:
                flash("This is an admin account. Please select 'Admin' to login.", "danger")
            return render_template("login.html", selected_role=role)

        # ── Success ────────────────────────────────────────────────────────────
        login_user(user, remember=remember)
        next_page = request.args.get("next")

        if user.role == "admin":
            return redirect(next_page or url_for("admin.dashboard"))
        return redirect(next_page or url_for("student.dashboard"))

    # GET — default selected role is student
    return render_template("login.html", selected_role="student")


# ── Logout ─────────────────────────────────────────────────────────────────────
@auth.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


# ── Visitor logout ─────────────────────────────────────────────────────────────
@auth.route("/visitor-logout")
def visitor_logout():
    if current_user.is_authenticated:
        logout_user()
    return redirect(url_for("student.public_notices"))