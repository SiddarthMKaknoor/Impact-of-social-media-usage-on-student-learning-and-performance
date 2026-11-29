from datetime import date, datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    student_id = db.Column(db.String(40), unique=True)
    department = db.Column(db.String(100))
    semester = db.Column(db.String(30))
    role = db.Column(db.String(20), nullable=False, default="student")
    password_hash = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    enrollments = db.relationship("Enrollment", back_populates="user", cascade="all, delete-orphan")
    tasks = db.relationship("StudyTask", back_populates="user", cascade="all, delete-orphan")
    usage_records = db.relationship("UsageRecord", back_populates="user", cascade="all, delete-orphan")

    @property
    def is_active(self):
        return self.active


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(30), unique=True, nullable=False)
    description = db.Column(db.Text, default="")
    teacher_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    teacher = db.relationship("User", foreign_keys=[teacher_id])
    enrollments = db.relationship("Enrollment", back_populates="course", cascade="all, delete-orphan")


class Enrollment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id", ondelete="CASCADE"), nullable=False)
    joined_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    __table_args__ = (db.UniqueConstraint("user_id", "course_id", name="uq_enrollment"),)
    user = db.relationship("User", back_populates="enrollments")
    course = db.relationship("Course", back_populates="enrollments")


class StudyMaterial(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default="")
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id", ondelete="SET NULL"))
    uploader_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    access_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    course = db.relationship("Course")
    uploader = db.relationship("User", foreign_keys=[uploader_id])


class Discussion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    course_id = db.Column(db.Integer, db.ForeignKey("course.id", ondelete="SET NULL"))
    subject = db.Column(db.String(100), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    body = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    author = db.relationship("User", foreign_keys=[author_id])
    replies = db.relationship("Reply", back_populates="discussion", cascade="all, delete-orphan", order_by="Reply.created_at")


class Reply(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    discussion_id = db.Column(db.Integer, db.ForeignKey("discussion.id", ondelete="CASCADE"), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    discussion = db.relationship("Discussion", back_populates="replies")
    author = db.relationship("User", foreign_keys=[author_id])


class StudyTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    subject = db.Column(db.String(100), nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    reminder = db.Column(db.String(120))
    completed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    user = db.relationship("User", back_populates="tasks")


class StudySession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = db.Column(db.Integer, db.ForeignKey("study_task.id", ondelete="SET NULL"))
    studied_on = db.Column(db.Date, nullable=False, default=date.today)
    minutes = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    task = db.relationship("StudyTask")


class UsageRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    platform = db.Column(db.String(80), nullable=False)
    minutes = db.Column(db.Integer, nullable=False)
    purpose = db.Column(db.String(240), nullable=False)
    category = db.Column(db.String(20), nullable=False)
    recorded_on = db.Column(db.Date, nullable=False, default=date.today)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    user = db.relationship("User", back_populates="usage_records")


class AcademicRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    label = db.Column(db.String(100), nullable=False)
    value = db.Column(db.Float, nullable=False)
    record_date = db.Column(db.Date, nullable=False)
    user = db.relationship("User", foreign_keys=[user_id])


class Announcement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id", ondelete="CASCADE"), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    title = db.Column(db.String(160), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    course = db.relationship("Course")
    author = db.relationship("User", foreign_keys=[author_id])


class MaterialAccess(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    material_id = db.Column(db.Integer, db.ForeignKey("study_material.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False)
    accessed_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class Report(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content_type = db.Column(db.String(30), nullable=False)
    content_id = db.Column(db.Integer, nullable=False)
    reporter_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    reason = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    reporter = db.relationship("User", foreign_keys=[reporter_id])