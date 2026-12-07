
from flask import (
    Flask,
    request,
    send_from_directory,
    redirect,
    session,
    jsonify
)

from werkzeug.security import generate_password_hash, check_password_hash

import sqlite3
import os
import sys
import json
import pandas as pd


app = Flask(__name__)

# Secret key (development only)
app.secret_key = "mplads_ai_development_secret_key"


# ---------------- PROJECT PATHS ----------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

FRONTEND_FOLDER = os.path.abspath(
    os.path.join(BASE_DIR, "..", "frontend")
)

DATABASE_PATH = os.path.join(BASE_DIR, "mplads.db")


# ---------------- AI ENGINE CONFIGURATION ----------------

AI_PROJECT_DIR = os.path.abspath(
    os.path.join(BASE_DIR, "..", "CODING 1")
)

AI_SRC_DIR = os.path.join(AI_PROJECT_DIR, "src")

AI_HISTORY_PATH = os.path.join(
    AI_PROJECT_DIR,
    "data",
    "raw",
    "historical_projects.csv"
)

if AI_SRC_DIR not in sys.path:
    sys.path.insert(0, AI_SRC_DIR)

from combined_risk_engine import analyze_proposals


# Temporary assumed technical score
DEFAULT_TECHNICAL_SCORE = 75


# Allowed project categories
ALLOWED_CATEGORIES = [
    "Street Lighting",
    "Water Supply",
    "School Renovation",
    "Road Construction",
    "Community Hall",
    "Health Centre Renovation",
    "Drainage"
]


# ---------------- DATABASE CONNECTION ----------------

def get_db_connection():

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    return connection


# ---------------- HOME PAGE ----------------

@app.route("/")
def home():

    return send_from_directory(FRONTEND_FOLDER, "index.html")


# ---------------- COMPANY REGISTRATION ----------------

@app.route("/register", methods=["POST"])
def register():

    company_name = request.form.get("companyName")
    owner_name = request.form.get("ownerName")
    email = request.form.get("email")
    phone = request.form.get("phone")
    registration_no = request.form.get("registrationNo")
    address = request.form.get("address")
    password = request.form.get("password")

    if not all([
        company_name,
        owner_name,
        email,
        phone,
        registration_no,
        address,
        password
    ]):
        return "Please fill all required fields."

    password_hash = generate_password_hash(password)

    connection = get_db_connection()

    try:

        connection.execute("""
            INSERT INTO users (
                company_name,
                owner_name,
                email,
                phone,
                registration_no,
                address,
                password_hash,
                role,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'company', 'pending')
        """, (
            company_name,
            owner_name,
            email,
            phone,
            registration_no,
            address,
            password_hash
        ))

        connection.commit()

    except sqlite3.IntegrityError:

        connection.close()

        return "Email or registration number already exists."

    connection.close()

    return redirect("/registration-success.html")


# ---------------- LOGIN ----------------

@app.route("/login", methods=["POST"])
def login():

    email = request.form.get("email")
    password = request.form.get("password")
    role = request.form.get("role")

    connection = get_db_connection()

    user = connection.execute("""
        SELECT * FROM users
        WHERE email = ? AND role = ?
    """, (email, role)).fetchone()

    connection.close()

    if user is None:
        return "Invalid email or role."

    if not check_password_hash(user["password_hash"], password):
        return "Incorrect password."

    if user["status"] != "approved" and user["role"] == "company":
        return "Your registration is still pending approval."

    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["company_name"] = user["company_name"]

    if role == "admin":
        return redirect("/admin-dashboard")

    return redirect("/company-dashboard")


# ---------------- ADMIN DASHBOARD ----------------

@app.route("/admin-dashboard")
def admin_dashboard():

    if "user_id" not in session or session.get("role") != "admin":
        return redirect("/login")

    return send_from_directory(
        FRONTEND_FOLDER,
        "admin-dashboard.html"
    )


# ---------------- ADMIN PROJECTS PAGE ----------------

@app.route("/admin-projects")
def admin_projects():

    if "user_id" not in session or session.get("role") != "admin":
        return redirect("/login")

    return send_from_directory(
        FRONTEND_FOLDER,
        "admin-projects.html"
    )


# ---------------- CREATE PROJECT ----------------

@app.route("/admin-projects/create", methods=["POST"])
def create_project():

    if "user_id" not in session or session.get("role") != "admin":
        return redirect("/login")

    project_title = request.form.get("projectTitle")
    description = request.form.get("description")
    location = request.form.get("location")
    budget = request.form.get("budget")
    duration = request.form.get("duration")
    requirements = request.form.get("requirements")
    project_category = request.form.get("projectCategory")

    if not all([
        project_title,
        description,
        location,
        budget,
        duration,
        project_category
    ]):
        return "Please fill all required project details."

    if project_category not in ALLOWED_CATEGORIES:
        return "Invalid project category."

    try:

        budget = float(budget)
        duration = int(duration)

        if budget <= 0 or duration <= 0:
            return "Budget and duration must be greater than zero."

    except (ValueError, TypeError):

        return "Please enter valid budget and duration."

    connection = get_db_connection()

    try:

        connection.execute("""
            INSERT INTO projects (
                project_title,
                description,
                location,
                project_category,
                budget,
                duration_days,
                requirements,
                status,
                created_by
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'published', ?)
        """, (
            project_title,
            description,
            location,
            project_category,
            budget,
            duration,
            requirements,
            session["user_id"]
        ))

        connection.commit()

    except sqlite3.Error as error:

        connection.rollback()
        print("Project creation error:", error)

        return "Unable to create project."

    finally:

        connection.close()

    return redirect("/admin-projects")


# ---------------- FETCH ADMIN PROJECTS ----------------

@app.route("/api/admin/projects")
def get_admin_projects():

    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401

    connection = get_db_connection()

    projects = connection.execute("""
        SELECT
            id,
            project_title,
            description,
            location,
            project_category,
            budget,
            duration_days,
            requirements,
            status,
            created_at
        FROM projects
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return jsonify([dict(project) for project in projects])


# ---------------- ADMIN APPROVE / REJECT PROPOSAL ----------------

@app.route(
    "/api/admin/proposals/<int:proposal_id>/status",
    methods=["POST"]
)
def update_proposal_status(proposal_id):

    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({
            "error": "Unauthorized access."
        }), 401

    data = request.get_json(silent=True)
    status = data.get("status") if data else None

    if status not in ["approved", "rejected"]:
        return jsonify({
            "error": "Invalid proposal status."
        }), 400

    connection = get_db_connection()

    try:

        connection.execute("BEGIN IMMEDIATE")

        proposal = connection.execute("""
            SELECT id, project_id, status
            FROM proposals
            WHERE id = ?
        """, (proposal_id,)).fetchone()

        if proposal is None:
            return jsonify({
                "error": "Proposal not found."
            }), 404

        if proposal["status"] != "submitted":
            return jsonify({
                "error": "This proposal has already received a decision."
            }), 409

        project_id = proposal["project_id"]

        # Manual rejection
        if status == "rejected":

            connection.execute("""
                UPDATE proposals
                SET status = 'rejected'
                WHERE id = ?
            """, (proposal_id,))

            connection.commit()

            return jsonify({
                "message": "Proposal rejected successfully.",
                "status": "rejected"
            }), 200

        # Check project status
        project = connection.execute("""
            SELECT id, status
            FROM projects
            WHERE id = ?
        """, (project_id,)).fetchone()

        if project is None:
            return jsonify({
                "error": "Associated project not found."
            }), 404

        if project["status"] != "published":
            return jsonify({
                "error": "This project is already closed."
            }), 409

        # Check existing approval
        existing_approval = connection.execute("""
            SELECT id
            FROM proposals
            WHERE project_id = ?
            AND status = 'approved'
        """, (project_id,)).fetchone()

        if existing_approval is not None:
            return jsonify({
                "error": "Another proposal has already been approved."
            }), 409

        # Approve selected proposal
        connection.execute("""
            UPDATE proposals
            SET status = 'approved'
            WHERE id = ?
        """, (proposal_id,))

        # Reject remaining submitted proposals
        connection.execute("""
            UPDATE proposals
            SET status = 'rejected'
            WHERE project_id = ?
            AND id != ?
            AND status = 'submitted'
        """, (project_id, proposal_id))

        # Close project
        connection.execute("""
            UPDATE projects
            SET status = 'closed'
            WHERE id = ?
        """, (project_id,))

        connection.commit()

        return jsonify({
            "message": "Proposal approved. Other pending proposals rejected and project closed.",
            "status": "approved",
            "project_status": "closed"
        }), 200

    except sqlite3.Error as error:

        connection.rollback()

        print("Proposal status update error:", error)

        return jsonify({
            "error": "Unable to update proposal status."
        }), 500

    finally:

        connection.close()


# ---------------- DELETE ADMIN PROJECT ----------------

@app.route(
    "/api/admin/projects/<int:project_id>",
    methods=["DELETE"]
)
def delete_project(project_id):

    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({
            "error": "Unauthorized access."
        }), 401

    connection = get_db_connection()

    try:

        project = connection.execute("""
            SELECT id
            FROM projects
            WHERE id = ?
        """, (project_id,)).fetchone()

        if project is None:
            return jsonify({
                "error": "Project not found."
            }), 404

        proposal_count = connection.execute("""
            SELECT COUNT(*)
            FROM proposals
            WHERE project_id = ?
        """, (project_id,)).fetchone()[0]

        if proposal_count > 0:
            return jsonify({
                "error": "This project has submitted proposals. Please review them before deleting the project."
            }), 409

        connection.execute("""
            DELETE FROM projects
            WHERE id = ?
        """, (project_id,))

        connection.commit()

        return jsonify({
            "message": "Project deleted successfully."
        }), 200

    except sqlite3.Error as error:

        connection.rollback()

        print("Project deletion error:", error)

        return jsonify({
            "error": "Unable to delete project."
        }), 500

    finally:

        connection.close()


# ---------------- CLOSE ADMIN PROJECT ----------------

@app.route(
    "/api/admin/projects/<int:project_id>/close",
    methods=["POST"]
)
def close_project(project_id):

    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({
            "error": "Unauthorized access."
        }), 401

    connection = get_db_connection()

    try:

        project = connection.execute("""
            SELECT id, status
            FROM projects
            WHERE id = ?
        """, (project_id,)).fetchone()

        if project is None:
            return jsonify({
                "error": "Project not found."
            }), 404

        if project["status"] != "published":
            return jsonify({
                "error": "This project is already closed or unavailable."
            }), 409

        connection.execute("""
            UPDATE projects
            SET status = 'closed'
            WHERE id = ?
        """, (project_id,))

        connection.commit()

        return jsonify({
            "message": "Project closed successfully."
        }), 200

    except sqlite3.Error as error:

        connection.rollback()

        print("Project closing error:", error)

        return jsonify({
            "error": "Unable to close project."
        }), 500

    finally:

        connection.close()


# ---------------- ADMIN REGISTRATIONS ----------------

@app.route("/api/admin/registrations")
def get_registrations():

    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401

    connection = get_db_connection()

    registrations = connection.execute("""
        SELECT
            id,
            company_name,
            owner_name,
            email,
            phone,
            registration_no,
            address,
            status
        FROM users
        WHERE role = 'company'
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return jsonify([dict(row) for row in registrations])


# ---------------- APPROVE / REJECT COMPANY ----------------

@app.route("/api/admin/registration/<int:user_id>/status", methods=["POST"])
def update_registration_status(user_id):

    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()

    status = data.get("status") if data else None

    if status not in ["approved", "rejected"]:
        return jsonify({"error": "Invalid status"}), 400

    connection = get_db_connection()

    connection.execute("""
        UPDATE users
        SET status = ?
        WHERE id = ? AND role = 'company'
    """, (status, user_id))

    connection.commit()
    connection.close()

    return jsonify({
        "message": "Registration status updated successfully"
    })


# ---------------- COMPANY DASHBOARD ----------------

@app.route("/company-dashboard")
def company_dashboard():

    if "user_id" not in session or session.get("role") != "company":
        return redirect("/login")

    return send_from_directory(
        FRONTEND_FOLDER,
        "company-dashboard.html"
    )


# ---------------- FETCH PUBLISHED PROJECTS FOR COMPANY ----------------

@app.route("/api/company/projects")
def get_company_projects():

    if "user_id" not in session or session.get("role") != "company":
        return jsonify({"error": "Unauthorized access"}), 401

    connection = get_db_connection()

    company = connection.execute("""
        SELECT status
        FROM users
        WHERE id = ? AND role = 'company'
    """, (session["user_id"],)).fetchone()

    if company is None or company["status"] != "approved":

        connection.close()

        return jsonify({
            "error": "Your company is not approved to view projects."
        }), 403

    projects = connection.execute("""
        SELECT
            id,
            project_title,
            description,
            location,
            project_category,
            budget,
            duration_days,
            requirements,
            status,
            created_at
        FROM projects
        WHERE status = 'published'
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return jsonify([dict(project) for project in projects])


# ---------------- FETCH SINGLE PROJECT FOR PROPOSAL ----------------

@app.route("/api/company/project/<int:project_id>")
def get_company_project(project_id):

    if "user_id" not in session or session.get("role") != "company":
        return jsonify({"error": "Unauthorized access"}), 401

    connection = get_db_connection()

    company = connection.execute("""
        SELECT status
        FROM users
        WHERE id = ? AND role = 'company'
    """, (session["user_id"],)).fetchone()

    if company is None or company["status"] != "approved":

        connection.close()

        return jsonify({
            "error": "Company is not approved to view projects."
        }), 403

    project = connection.execute("""
        SELECT
            id,
            project_title,
            description,
            location,
            project_category,
            budget,
            duration_days,
            requirements
        FROM projects
        WHERE id = ? AND status = 'published'
    """, (project_id,)).fetchone()

    connection.close()

    if project is None:
        return jsonify({"error": "Project not found"}), 404

    return jsonify(dict(project))


# ---------------- SUBMIT COMPANY PROPOSAL ----------------

@app.route("/api/company/proposals", methods=["POST"])
def submit_proposal():

    if "user_id" not in session or session.get("role") != "company":
        return jsonify({
            "error": "Unauthorized access. Please log in as a company."
        }), 401

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "error": "Invalid proposal data."
        }), 400

    project_id = data.get("project_id")
    quoted_cost = data.get("quoted_cost")
    duration = data.get("duration")

    technical_approach = data.get("technical_approach")
    specifications = data.get("specifications")
    mandatory_compliance = data.get("mandatory_compliance")

    experience = data.get("experience")
    additional_details = data.get("additional_details", "")

    if not all([
        project_id,
        quoted_cost is not None,
        duration is not None,
        technical_approach,
        specifications,
        experience,
        mandatory_compliance is not None
    ]):
        return jsonify({
            "error": "Please provide all required proposal details."
        }), 400

    try:

        project_id = int(project_id)
        quoted_cost = float(quoted_cost)
        duration = int(duration)

        if (
            project_id <= 0
            or quoted_cost <= 0
            or duration <= 0
            or not quoted_cost < float("inf")
        ):
            raise ValueError

    except (ValueError, TypeError, OverflowError):

        return jsonify({
            "error": "Please enter valid numeric values."
        }), 400

    try:

        mandatory_compliance = int(mandatory_compliance)

        if mandatory_compliance not in [0, 1]:
            raise ValueError

    except (ValueError, TypeError):

        return jsonify({
            "error": "Please select a valid mandatory compliance option."
        }), 400

    technical_approach = str(technical_approach).strip()
    specifications = str(specifications).strip()
    experience = str(experience).strip()
    additional_details = str(additional_details).strip()

    if not all([
        technical_approach,
        specifications,
        experience
    ]):
        return jsonify({
            "error": "Technical approach, specifications and experience cannot be empty."
        }), 400

    technical_score = DEFAULT_TECHNICAL_SCORE

    connection = get_db_connection()

    try:

        company = connection.execute("""
            SELECT status
            FROM users
            WHERE id = ? AND role = 'company'
        """, (session["user_id"],)).fetchone()

        if company is None or company["status"] != "approved":

            return jsonify({
                "error": "Your company is not approved to submit proposals."
            }), 403

        project = connection.execute("""
            SELECT id
            FROM projects
            WHERE id = ? AND status = 'published'
        """, (project_id,)).fetchone()

        if project is None:

            return jsonify({
                "error": "Project not found or no longer available."
            }), 404

        connection.execute("""
            INSERT INTO proposals (
                project_id,
                company_id,
                quoted_cost,
                duration_days,
                technical_approach,
                specifications,
                mandatory_compliance,
                technical_score,
                experience,
                additional_details,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'submitted')
        """, (
            project_id,
            session["user_id"],
            quoted_cost,
            duration,
            technical_approach,
            specifications,
            mandatory_compliance,
            technical_score,
            experience,
            additional_details
        ))

        connection.commit()

        return jsonify({
            "message": "Proposal submitted successfully!",
            "technical_score": technical_score,
            "technical_score_note": "Temporary assumed score, not an actual technical evaluation."
        }), 201

    except sqlite3.IntegrityError:

        return jsonify({
            "error": "You have already submitted a proposal for this project."
        }), 409

    except sqlite3.Error as error:

        connection.rollback()
        print("Proposal submission database error:", error)

        return jsonify({
            "error": "Database error while submitting proposal."
        }), 500

    finally:

        connection.close()


# ---------------- FETCH COMPANY'S SUBMITTED PROPOSALS ----------------

@app.route("/api/company/proposals", methods=["GET"])
def get_company_proposals():

    if "user_id" not in session or session.get("role") != "company":
        return jsonify({
            "error": "Unauthorized access."
        }), 401

    connection = get_db_connection()

    try:

        proposals = connection.execute("""
            SELECT
                p.id AS proposal_id,
                p.project_id,
                p.quoted_cost,
                p.duration_days,
                p.technical_approach,
                p.specifications,
                p.experience,
                p.additional_details,
                p.status,
                p.created_at,
                pr.project_title,
                pr.location

            FROM proposals p

            JOIN projects pr
                ON p.project_id = pr.id

            WHERE p.company_id = ?

            ORDER BY p.created_at DESC
        """, (session["user_id"],)).fetchall()

        return jsonify([dict(row) for row in proposals])

    except sqlite3.Error as error:

        print("Company proposal fetching error:", error)

        return jsonify({
            "error": "Unable to fetch company proposals."
        }), 500

    finally:

        connection.close()


# ---------------- ADMIN PROPOSAL REVIEW PAGE ----------------

@app.route("/admin-proposals")
def admin_proposals():

    if "user_id" not in session or session.get("role") != "admin":
        return redirect("/login")

    return send_from_directory(
        FRONTEND_FOLDER,
        "admin-proposals.html"
    )


# ---------------- FETCH ALL PROPOSALS FOR ADMIN ----------------

@app.route("/api/admin/proposals")
def get_all_proposals():

    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({"error": "Unauthorized access"}), 401

    connection = get_db_connection()

    try:

        proposals = connection.execute("""
            SELECT
                p.id AS proposal_id,
                p.project_id,
                p.company_id,
                p.quoted_cost,
                p.duration_days,
                p.technical_approach,
                p.specifications,
                p.mandatory_compliance,
                p.technical_score,
                p.experience,
                p.additional_details,
                p.status,
                p.created_at,

                pr.project_title,
                pr.description AS project_description,
                pr.location,
                pr.project_category,
                pr.budget AS project_budget,

                u.company_name,
                u.owner_name,
                u.email,
                u.phone,
                u.registration_no,
                u.address

            FROM proposals p

            JOIN projects pr
                ON p.project_id = pr.id

            JOIN users u
                ON p.company_id = u.id

            ORDER BY p.created_at DESC
        """).fetchall()

        return jsonify([dict(row) for row in proposals])

    except sqlite3.Error as error:

        print("Proposal fetching error:", error)

        return jsonify({
            "error": "Unable to fetch proposals."
        }), 500

    finally:

        connection.close()


# ---------------- DELETE ADMIN PROPOSAL ----------------

@app.route(
    "/api/admin/proposals/<int:proposal_id>",
    methods=["DELETE"]
)
def delete_proposal(proposal_id):

    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({
            "error": "Unauthorized access."
        }), 401

    connection = get_db_connection()

    try:

        proposal = connection.execute("""
            SELECT id
            FROM proposals
            WHERE id = ?
        """, (proposal_id,)).fetchone()

        if proposal is None:
            return jsonify({
                "error": "Proposal not found."
            }), 404

        connection.execute("""
            DELETE FROM proposals
            WHERE id = ?
        """, (proposal_id,))

        connection.commit()

        return jsonify({
            "message": "Proposal deleted successfully."
        }), 200

    except sqlite3.Error as error:

        connection.rollback()

        print("Proposal deletion error:", error)

        return jsonify({
            "error": "Unable to delete proposal."
        }), 500

    finally:

        connection.close()


# ---------------- ADMIN AI PROPOSAL ANALYSIS ----------------

@app.route("/api/admin/ai-analysis")
def get_ai_analysis():

    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({"error": "Unauthorized access"}), 401

    connection = get_db_connection()

    try:

        rows = connection.execute("""
            SELECT
                p.id AS proposal_id,
                p.project_id,
                u.company_name,
                p.quoted_cost AS quoted_cost_inr,
                p.duration_days,
                p.technical_score AS technical_score_0_100,
                p.specifications,
                p.mandatory_compliance,
                pr.project_category

            FROM proposals p

            JOIN projects pr
                ON p.project_id = pr.id

            JOIN users u
                ON p.company_id = u.id

            ORDER BY p.id
        """).fetchall()

        if not rows:
            return jsonify([])

        proposals = pd.DataFrame([dict(row) for row in rows])

        proposals["technical_score_0_100"] = (
            proposals["technical_score_0_100"].fillna(
                DEFAULT_TECHNICAL_SCORE
            )
        )

        proposals["mandatory_compliance"] = (
            proposals["mandatory_compliance"].fillna(0).astype(bool)
        )

        if not os.path.exists(AI_HISTORY_PATH):
            return jsonify({
                "error": "Historical project dataset was not found.",
                "details": AI_HISTORY_PATH
            }), 500

        history = pd.read_csv(AI_HISTORY_PATH)

        report = analyze_proposals(
            proposals,
            history,
            save_reports=False
        )

        results = json.loads(
            report.to_json(orient="records")
        )

        return jsonify(results)

    except Exception as error:

        print("AI analysis error:", error)

        return jsonify({
            "error": "Unable to analyse proposals.",
            "details": str(error)
        }), 500

    finally:

        connection.close()


# ---------------- DASHBOARD REDIRECT ----------------

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect("/login")

    if session.get("role") == "admin":
        return redirect("/admin-dashboard")

    return redirect("/company-dashboard")


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/login.html")


# ---------------- FRONTEND STATIC FILES ----------------

@app.route("/<path:filename>")
def frontend_files(filename):

    if filename == "admin-dashboard.html":
        return redirect("/admin-dashboard")

    if filename == "company-dashboard.html":
        return redirect("/company-dashboard")

    if filename == "admin-projects.html":
        return redirect("/admin-projects")

    if filename == "admin-proposals.html":
        return redirect("/admin-proposals")

    return send_from_directory(FRONTEND_FOLDER, filename)


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":

    app.run(debug=True)
