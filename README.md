# EduConnect

EduConnect is a small Flask and SQLite learning-community application for exploring how students use social platforms alongside their studies. It includes course groups, PDF resources, academic discussions, study planning, voluntary usage reflections, and private activity reports.

Usage and academic information are user-entered. The application does not connect to social accounts, read messages, monitor device activity, or infer that social media causes a change in grades.

## Project layout

```text
.
|-- app.py                 Flask app factory, routes, access control, demo seed command
|-- models.py              SQLite data models and relationships
|-- templates/              Jinja pages for public, student, teacher and admin workflows
|-- static/css/style.css   Responsive application styles
|-- tests/test_app.py      Flask test-client coverage
|-- instance/              Created automatically for the SQLite database and uploads
|-- requirements.txt
```

## Run locally on Windows

Install Python 3.10 or later, then open PowerShell in this project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
flask --app app seed-demo
flask --app app run --debug
```

Open http://127.0.0.1:5000. The database and private PDF uploads are created in `instance/` on first run.

The demo seed command creates these accounts with password `DemoPass123!`:

| Role | Email |
| --- | --- |
| Student | `student@educonnect.test` |
| Teacher | `teacher@educonnect.test` |
| Admin | `admin@educonnect.test` |

Public registration intentionally creates student accounts only. Teacher and administrator accounts should be created or promoted by an administrator. The sample credentials are for local demonstration only.

To use a different database or secret key, set `DATABASE_URL` and `EDUCONNECT_SECRET_KEY` in the environment before starting the server. Replace the development key and use a production WSGI server before deploying publicly. Uploaded PDFs are limited to 8 MB and stored outside the static web directory.

## Run tests

```powershell
python -m unittest discover -s tests -v
```

The tests use an in-memory SQLite database and do not touch the local demonstration database.

## Main data model

`User`, `Course`, and `Enrollment` represent accounts and course membership. `StudyMaterial` and `MaterialAccess` record shared PDF resources and downloads. `Discussion`, `Reply`, and `Report` support academic conversations and moderation. `StudyTask` and `StudySession` store planning and self-entered study minutes. `UsageRecord` and `AcademicRecord` contain private student observations. `Announcement` contains course updates.

## Notes

- Chart.js and Font Awesome are loaded from their public CDNs; an internet connection is needed for those icons and charts to render.
- CSRF protection is enabled for form submissions.
- Passwords use Werkzeug's secure password hashing.
- The weekly report summarizes only records the signed-in student entered or actions they performed in EduConnect.