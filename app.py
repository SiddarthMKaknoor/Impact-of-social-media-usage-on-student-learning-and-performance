import os
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from models import AcademicRecord, Announcement, Course, Discussion, Enrollment, MaterialAccess, Reply, Report, StudyMaterial, StudySession, StudyTask, UsageRecord, User, db


BASE_DIR = Path(__file__).resolve().parent
ALLOWED_UPLOAD_EXTENSIONS = {"pdf"}


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("EDUCONNECT_SECRET_KEY", "dev-key-change-before-deployment"),
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL", f"sqlite:///{Path(app.instance_path) / 'educonnect.db'}"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=9 * 1024 * 1024,
        UPLOAD_FOLDER=os.environ.get("UPLOAD_FOLDER", str(Path(app.instance_path) / "uploads")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    CSRFProtect(app)

    login_manager = LoginManager()
    login_manager.login_view = "login"
    login_manager.login_message_category = "info"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.context_processor
    def inject_template_values():
        return {"today": date.today(), "date": date}

    with app.app_context():
        db.create_all()

    register_routes(app)

    @app.cli.command("seed-demo")
    def seed_demo():
        """Create demonstration accounts and sample courses when missing."""
        users = [
            ("Avery Student", "student@educonnect.test", "student", "STU-1001"),
            ("Jordan Teacher", "teacher@educonnect.test", "teacher", None),
            ("Casey Admin", "admin@educonnect.test", "admin", None),
        ]
        for name, email, role, student_id in users:
            if not User.query.filter_by(email=email).first():
                db.session.add(User(name=name, email=email, role=role, student_id=student_id,
                                    password_hash=generate_password_hash("DemoPass123!")))
        db.session.commit()
        teacher = User.query.filter_by(email="teacher@educonnect.test").first()
        if not Course.query.filter_by(code="BIO-201").first():
            courses = [
                Course(name="Human Biology", code="BIO-201", description="Systems, health and evidence-based learning.", teacher_id=teacher.id),
                Course(name="Research Methods", code="RES-110", description="Build strong questions and thoughtful studies.", teacher_id=teacher.id),
            ]
            db.session.add_all(courses)
            db.session.commit()
            student = User.query.filter_by(email="student@educonnect.test").first()
            db.session.add(Enrollment(user_id=student.id, course_id=courses[0].id))
            db.session.add(Announcement(course_id=courses[0].id, author_id=teacher.id,
                                        title="Welcome to Human Biology", body="Share useful resources and bring your questions to the forum."))
            db.session.add(Discussion(author_id=student.id, course_id=courses[0].id, subject="Human Biology",
                                      title="How should I organize revision notes?", body="I am looking for a practical way to connect lecture notes with the readings."))
            db.session.commit()
        print("Demo accounts use password DemoPass123!: student@educonnect.test, teacher@educonnect.test, admin@educonnect.test")

    return app


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def can_manage_course(course):
    return current_user.role == "admin" or course.teacher_id == current_user.id


def register_routes(app):
    @app.route("/")
    def home():
        courses = Course.query.order_by(Course.name).limit(3).all()
        return render_template("home.html", courses=courses)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            student_id = request.form.get("student_id", "").strip()
            department = request.form.get("department", "").strip()
            semester = request.form.get("semester", "").strip()
            password = request.form.get("password", "")
            if not all((name, email, student_id, department, semester, password)):
                flash("Complete every field to create your student account.", "error")
            elif len(password) < 10:
                flash("Use a password with at least 10 characters.", "error")
            elif User.query.filter((User.email == email) | (User.student_id == student_id)).first():
                flash("That email or student ID is already registered.", "error")
            else:
                user = User(name=name, email=email, student_id=student_id, department=department,
                            semester=semester, role="student", password_hash=generate_password_hash(password))
                db.session.add(user)
                db.session.commit()
                login_user(user)
                flash("Your account is ready. Welcome to EduConnect.", "success")
                return redirect(url_for("dashboard"))
        return render_template("auth.html", mode="register")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = User.query.filter_by(email=email).first()
            if not user or not user.active or not check_password_hash(user.password_hash, password):
                flash("Email or password was not recognized.", "error")
            else:
                login_user(user)
                return redirect(url_for("dashboard"))
        return render_template("auth.html", mode="login")

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        logout_user()
        flash("You have been signed out.", "info")
        return redirect(url_for("home"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        if current_user.role == "teacher":
            return redirect(url_for("teacher_dashboard"))
        if current_user.role == "admin":
            return redirect(url_for("admin_dashboard"))
        today = date.today()
        tasks = StudyTask.query.filter_by(user_id=current_user.id, completed=False).order_by(StudyTask.due_date).limit(5).all()
        course_ids = [enrollment.course_id for enrollment in current_user.enrollments]
        announcements = Announcement.query.filter(Announcement.course_id.in_(course_ids)).order_by(Announcement.created_at.desc()).limit(4).all() if course_ids else []
        discussions = Discussion.query.filter_by(status="active").order_by(Discussion.created_at.desc()).limit(4).all()
        usage_total = db.session.query(func.coalesce(func.sum(UsageRecord.minutes), 0)).filter_by(user_id=current_user.id, recorded_on=today).scalar()
        enrolled_ids = {enrollment.course_id for enrollment in current_user.enrollments}
        return render_template("dashboard.html", tasks=tasks, announcements=announcements,
                       discussions=discussions, today_usage=usage_total,
                       all_courses=Course.query.order_by(Course.name).all(), enrolled_ids=enrolled_ids,
                       now_date=today.strftime("%A, %B %d"))

    @app.post("/courses/<int:course_id>/join")
    @role_required("student")
    def join_course(course_id):
        course = db.get_or_404(Course, course_id)
        if not Enrollment.query.filter_by(user_id=current_user.id, course_id=course.id).first():
            db.session.add(Enrollment(user_id=current_user.id, course_id=course.id))
            db.session.commit()
            flash(f"You joined {course.name}.", "success")
        return redirect(request.referrer or url_for("dashboard"))

    @app.route("/materials", methods=["GET", "POST"])
    @login_required
    def materials():
        if request.method == "POST":
            if current_user.role not in {"student", "teacher"}:
                abort(403)
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            course_id = request.form.get("course_id", type=int)
            upload = request.files.get("file")
            if not title or not upload or not upload.filename:
                flash("Add a title and choose a PDF file.", "error")
            elif Path(upload.filename).suffix.lower() != ".pdf":
                flash("Only PDF files are accepted.", "error")
            elif not valid_pdf_upload(upload):
                flash("Choose a valid PDF file no larger than 8 MB.", "error")
            elif course_id and not course_is_accessible(course_id):
                abort(403)
            else:
                filename = secure_filename(upload.filename)
                stored_name = f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}_{filename}"
                upload.save(Path(app.config["UPLOAD_FOLDER"]) / stored_name)
                db.session.add(StudyMaterial(title=title, description=description, course_id=course_id,
                                             filename=stored_name, original_filename=filename, uploader_id=current_user.id))
                db.session.commit()
                flash("Study material uploaded.", "success")
                return redirect(url_for("materials"))
        items = StudyMaterial.query.order_by(StudyMaterial.created_at.desc()).all()
        courses = Course.query.order_by(Course.name).all()
        return render_template("materials.html", materials=items, courses=courses)

    def course_is_accessible(course_id):
        course = db.session.get(Course, course_id)
        if not course:
            return False
        return current_user.role == "admin" or course.teacher_id == current_user.id or bool(Enrollment.query.filter_by(user_id=current_user.id, course_id=course_id).first())

    def valid_pdf_upload(upload):
        upload.stream.seek(0, os.SEEK_END)
        size = upload.stream.tell()
        upload.stream.seek(0)
        return size <= 8 * 1024 * 1024 and upload.stream.read(5) == b"%PDF-" and upload.stream.seek(0) == 0

    @app.get("/materials/<int:material_id>/download")
    @login_required
    def download_material(material_id):
        material = db.get_or_404(StudyMaterial, material_id)
        if material.course_id and not course_is_accessible(material.course_id):
            abort(403)
        db.session.add(MaterialAccess(material_id=material.id, user_id=current_user.id))
        material.access_count += 1
        db.session.commit()
        return send_from_directory(app.config["UPLOAD_FOLDER"], material.filename,
                                   as_attachment=True, download_name=material.original_filename)

    @app.post("/materials/<int:material_id>/delete")
    @login_required
    def delete_material(material_id):
        material = db.get_or_404(StudyMaterial, material_id)
        if current_user.role != "admin" and material.uploader_id != current_user.id:
            abort(403)
        (Path(app.config["UPLOAD_FOLDER"]) / material.filename).unlink(missing_ok=True)
        db.session.delete(material)
        db.session.commit()
        flash("Study material removed.", "success")
        return redirect(url_for("materials"))

    @app.route("/discussions", methods=["GET", "POST"])
    @login_required
    def discussions():
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            body = request.form.get("body", "").strip()
            subject = request.form.get("subject", "").strip()
            if not title or not body or not subject:
                flash("Add a subject, question title and details.", "error")
            else:
                discussion = Discussion(author_id=current_user.id, title=title, body=body, subject=subject)
                db.session.add(discussion)
                db.session.commit()
                flash("Your question is now in the forum.", "success")
                return redirect(url_for("discussion_detail", discussion_id=discussion.id))
        query = request.args.get("q", "").strip()
        subject_filter = request.args.get("subject", "").strip()
        statement = Discussion.query.filter(Discussion.status == "active")
        if query:
            statement = statement.filter((Discussion.title.ilike(f"%{query}%")) | (Discussion.body.ilike(f"%{query}%")))
        if subject_filter:
            statement = statement.filter(Discussion.subject == subject_filter)
        items = statement.order_by(Discussion.created_at.desc()).all()
        subjects = [row[0] for row in db.session.query(Discussion.subject).distinct().order_by(Discussion.subject).all()]
        return render_template("discussions.html", discussions=items, subjects=subjects, query=query, subject_filter=subject_filter)

    @app.route("/discussions/<int:discussion_id>", methods=["GET", "POST"])
    @login_required
    def discussion_detail(discussion_id):
        discussion = db.get_or_404(Discussion, discussion_id)
        if discussion.status != "active" and current_user.role != "admin":
            abort(404)
        if request.method == "POST":
            body = request.form.get("body", "").strip()
            if body:
                db.session.add(Reply(discussion_id=discussion.id, author_id=current_user.id, body=body))
                db.session.commit()
                flash("Reply posted.", "success")
                return redirect(url_for("discussion_detail", discussion_id=discussion.id))
            flash("Write a reply before posting.", "error")
        return render_template("discussion_detail.html", discussion=discussion)

    @app.post("/discussions/<int:discussion_id>/report")
    @login_required
    def report_discussion(discussion_id):
        discussion = db.get_or_404(Discussion, discussion_id)
        reason = request.form.get("reason", "").strip()
        if reason:
            db.session.add(Report(content_type="discussion", content_id=discussion.id,
                                  reporter_id=current_user.id, reason=reason))
            discussion.status = "reported"
            db.session.commit()
            flash("Thanks. The report has been sent to an administrator.", "success")
        return redirect(url_for("discussions"))

    @app.route("/planner", methods=["GET", "POST"])
    @role_required("student")
    def planner():
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            subject = request.form.get("subject", "").strip()
            due_date = request.form.get("due_date", "")
            reminder = request.form.get("reminder", "").strip()
            try:
                parsed_date = date.fromisoformat(due_date)
                if not title or not subject:
                    raise ValueError
                db.session.add(StudyTask(user_id=current_user.id, title=title, subject=subject,
                                         due_date=parsed_date, reminder=reminder or None))
                db.session.commit()
                flash("Study task added.", "success")
                return redirect(url_for("planner"))
            except ValueError:
                flash("Enter a task, subject and valid study date.", "error")
        tasks = StudyTask.query.filter_by(user_id=current_user.id).order_by(StudyTask.completed, StudyTask.due_date).all()
        return render_template("planner.html", tasks=tasks)

    @app.post("/planner/<int:task_id>/toggle")
    @role_required("student")
    def toggle_task(task_id):
        task = db.get_or_404(StudyTask, task_id)
        if task.user_id != current_user.id:
            abort(403)
        minutes = request.form.get("minutes", type=int)
        if not task.completed and minutes is not None:
            if not 1 <= minutes <= 1440:
                flash("Study time must be between 1 and 1440 minutes.", "error")
                return redirect(url_for("planner"))
            db.session.add(StudySession(user_id=current_user.id, task_id=task.id, minutes=minutes))
        task.completed = not task.completed
        db.session.commit()
        return redirect(url_for("planner"))

    @app.route("/usage", methods=["GET", "POST"])
    @role_required("student")
    def usage():
        if request.method == "POST":
            platform = request.form.get("platform", "").strip()
            purpose = request.form.get("purpose", "").strip()
            category = request.form.get("category", "")
            recorded_on = request.form.get("recorded_on", "")
            minutes = request.form.get("minutes", type=int)
            try:
                parsed_date = date.fromisoformat(recorded_on)
                if not platform or not purpose or category not in {"academic", "recreational"} or not minutes or not 1 <= minutes <= 1440 or parsed_date > date.today():
                    raise ValueError
                db.session.add(UsageRecord(user_id=current_user.id, platform=platform, purpose=purpose,
                                           category=category, recorded_on=parsed_date, minutes=minutes))
                db.session.commit()
                flash("Your self-reported usage entry was saved privately.", "success")
                return redirect(url_for("usage"))
            except ValueError:
                flash("Check the platform, purpose, date, category and time (1 to 1440 minutes).", "error")
        entries = UsageRecord.query.filter_by(user_id=current_user.id).order_by(UsageRecord.recorded_on.desc(), UsageRecord.id.desc()).limit(20).all()
        return render_template("usage.html", entries=entries)

    @app.route("/reports", methods=["GET", "POST"])
    @role_required("student")
    def reports():
        if request.method == "POST":
            value = request.form.get("value", type=float)
            label = request.form.get("label", "").strip()
            record_date = request.form.get("record_date", "")
            try:
                parsed_date = date.fromisoformat(record_date)
                if value is None or value < 0 or value > 100 or not label or parsed_date > date.today():
                    raise ValueError
                db.session.add(AcademicRecord(user_id=current_user.id, value=value, label=label, record_date=parsed_date))
                db.session.commit()
                flash("Private academic record added.", "success")
                return redirect(url_for("reports"))
            except ValueError:
                flash("Enter a label, date and numeric result from 0 to 100.", "error")
        start = date.today() - timedelta(days=6)
        usage_rows = UsageRecord.query.filter(UsageRecord.user_id == current_user.id,
                              UsageRecord.recorded_on >= start,
                              UsageRecord.recorded_on <= date.today()).all()
        tasks = StudyTask.query.filter(StudyTask.user_id == current_user.id, StudyTask.due_date >= start,
                           StudyTask.due_date <= date.today()).all()
        session_rows = db.session.query(StudySession.studied_on, func.coalesce(func.sum(StudySession.minutes), 0)).filter(
            StudySession.user_id == current_user.id,
            StudySession.studied_on >= start,
            StudySession.studied_on <= date.today(),
        ).group_by(StudySession.studied_on).all()
        study_minutes_by_day = {row[0]: row[1] for row in session_rows}
        daily_usage = {start + timedelta(days=offset): {"academic": 0, "recreational": 0} for offset in range(7)}
        for entry in usage_rows:
            daily_usage[entry.recorded_on][entry.category] += entry.minutes
        study_rows = db.session.query(StudyTask.due_date, func.count(StudyTask.id)).filter(
            StudyTask.user_id == current_user.id, StudyTask.completed.is_(True), StudyTask.due_date >= start
        ).group_by(StudyTask.due_date).all()
        completion_by_day = {row[0]: row[1] for row in study_rows}
        records = AcademicRecord.query.filter_by(user_id=current_user.id).order_by(AcademicRecord.record_date.desc()).all()
        week_start = datetime.combine(start, datetime.min.time())
        material_shared = StudyMaterial.query.filter(StudyMaterial.uploader_id == current_user.id,
                                                      StudyMaterial.created_at >= week_start).count()
        material_accessed = MaterialAccess.query.filter(MaterialAccess.user_id == current_user.id,
                                                         MaterialAccess.accessed_at >= week_start).count()
        discussion_participation = Discussion.query.filter(Discussion.author_id == current_user.id,
                                                            Discussion.created_at >= week_start).count()
        discussion_participation += Reply.query.filter(Reply.author_id == current_user.id,
                                                        Reply.created_at >= week_start).count()
        chart_data = {
            "labels": [day.strftime("%a") for day in daily_usage],
            "academic": [daily_usage[day]["academic"] for day in daily_usage],
            "recreational": [daily_usage[day]["recreational"] for day in daily_usage],
            "study_minutes": [study_minutes_by_day.get(day, 0) for day in daily_usage],
            "completed": [completion_by_day.get(day, 0) for day in daily_usage],
            "pending": [sum(1 for task in tasks if task.due_date == day and not task.completed) for day in daily_usage],
            "academic_labels": [record.record_date.strftime("%b %d") for record in reversed(records)],
            "academic_values": [record.value for record in reversed(records)],
        }
        totals = {"academic": sum(row["academic"] for row in daily_usage.values()),
                  "recreational": sum(row["recreational"] for row in daily_usage.values()),
                  "study_minutes": sum(study_minutes_by_day.values()),
                  "completed": sum(task.completed for task in tasks), "tasks": len(tasks),
                  "material_shared": material_shared, "material_accessed": material_accessed,
                  "discussion_participation": discussion_participation}
        return render_template("reports.html", chart_data=chart_data, totals=totals, records=records)

    @app.route("/teacher", methods=["GET", "POST"])
    @role_required("teacher")
    def teacher_dashboard():
        courses = Course.query.filter_by(teacher_id=current_user.id).order_by(Course.name).all()
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            body = request.form.get("body", "").strip()
            course_id = request.form.get("course_id", type=int)
            course = db.session.get(Course, course_id) if course_id else None
            if not course or not can_manage_course(course) or not title or not body:
                flash("Choose one of your courses and complete the announcement fields.", "error")
            else:
                db.session.add(Announcement(course_id=course.id, author_id=current_user.id, title=title, body=body))
                db.session.commit()
                flash("Announcement published to the course.", "success")
                return redirect(url_for("teacher_dashboard"))
        announcements = Announcement.query.filter(Announcement.author_id == current_user.id).order_by(Announcement.created_at.desc()).limit(8).all()
        questions = Discussion.query.filter_by(status="active").order_by(Discussion.created_at.desc()).limit(8).all()
        return render_template("teacher.html", courses=courses, announcements=announcements, discussions=questions)

    @app.route("/admin", methods=["GET", "POST"])
    @role_required("admin")
    def admin_dashboard():
        if request.method == "POST":
            action = request.form.get("action")
            if action == "course":
                name = request.form.get("name", "").strip()
                code = request.form.get("code", "").strip().upper()
                description = request.form.get("description", "").strip()
                teacher_id = request.form.get("teacher_id", type=int)
                teacher = db.session.get(User, teacher_id) if teacher_id else None
                if not name or not code or Course.query.filter_by(code=code).first():
                    flash("Course name and a unique course code are required.", "error")
                else:
                    db.session.add(Course(name=name, code=code, description=description,
                                          teacher_id=teacher.id if teacher and teacher.role == "teacher" else None))
                    db.session.commit()
                    flash("Course created.", "success")
            elif action == "assign":
                course = db.session.get(Course, request.form.get("course_id", type=int))
                teacher = db.session.get(User, request.form.get("teacher_id", type=int))
                if not course or (teacher and teacher.role != "teacher"):
                    flash("Choose a valid course and teacher.", "error")
                else:
                    course.teacher_id = teacher.id if teacher else None
                    db.session.commit()
                    flash("Course assignment updated.", "success")
            elif action == "user":
                user = db.session.get(User, request.form.get("user_id", type=int))
                role = request.form.get("role")
                if not user or role not in {"student", "teacher", "admin"} or user.id == current_user.id:
                    flash("That account change is not allowed.", "error")
                else:
                    user.role = role
                    user.active = request.form.get("active") == "yes"
                    db.session.commit()
                    flash("Account settings updated.", "success")
            elif action == "moderate":
                report = db.session.get(Report, request.form.get("report_id", type=int))
                if report:
                    discussion = db.session.get(Discussion, report.content_id) if report.content_type == "discussion" else None
                    if request.form.get("decision") == "remove" and discussion:
                        discussion.status = "removed"
                    else:
                        if discussion and discussion.status == "reported":
                            discussion.status = "active"
                    report.status = "resolved"
                    db.session.commit()
                    flash("Moderation decision saved.", "success")
            return redirect(url_for("admin_dashboard"))
        users = User.query.order_by(User.created_at.desc()).all()
        teachers = User.query.filter_by(role="teacher", active=True).order_by(User.name).all()
        courses = Course.query.order_by(Course.name).all()
        materials = StudyMaterial.query.order_by(StudyMaterial.created_at.desc()).all()
        reports = Report.query.filter_by(status="open").order_by(Report.created_at.desc()).all()
        stats = {"users": User.query.count(), "courses": Course.query.count(),
                 "materials": StudyMaterial.query.count(), "discussions": Discussion.query.count()}
        return render_template("admin.html", users=users, teachers=teachers, courses=courses,
                       materials=materials, reports=reports, stats=stats)


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")