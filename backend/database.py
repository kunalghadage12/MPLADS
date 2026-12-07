
import sqlite3
import os

# Database location
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "mplads.db")


def add_missing_columns(cursor, table_name, columns):
    """Safely add columns that do not already exist."""
    cursor.execute(f"PRAGMA table_info({table_name})")
    existing_columns = {
        row[1] for row in cursor.fetchall()
    }

    for column_name, column_definition in columns.items():
        if column_name not in existing_columns:
            cursor.execute(
                f"ALTER TABLE {table_name} "
                f"ADD COLUMN {column_name} {column_definition}"
            )


def create_database():

    connection = sqlite3.connect(DATABASE_PATH)
    cursor = connection.cursor()

    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT,
            owner_name TEXT,
            email TEXT UNIQUE,
            phone TEXT,
            registration_no TEXT UNIQUE,
            address TEXT,
            password_hash TEXT,
            role TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Projects table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_title TEXT NOT NULL,
            description TEXT NOT NULL,
            location TEXT NOT NULL,
            budget REAL NOT NULL,
            duration_days INTEGER NOT NULL,
            requirements TEXT,
            status TEXT DEFAULT 'draft',
            created_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users(id)
        )
    """)

    # Add project category to existing databases
    add_missing_columns(cursor, "projects", {
        "project_category": "TEXT"
    })

    # Proposals table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS proposals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            company_id INTEGER NOT NULL,
            quoted_cost REAL NOT NULL,
            duration_days INTEGER NOT NULL,
            technical_approach TEXT NOT NULL,
            experience TEXT NOT NULL,
            additional_details TEXT,
            status TEXT DEFAULT 'submitted',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (project_id) REFERENCES projects(id),
            FOREIGN KEY (company_id) REFERENCES users(id),

            UNIQUE (project_id, company_id)
        )
    """)

    # Add AI evaluation fields to existing databases
    add_missing_columns(cursor, "proposals", {
        "technical_score": "REAL",
        "mandatory_compliance": "INTEGER",
        "specifications": "TEXT"
    })

    connection.commit()
    connection.close()

    print("Database and tables created/updated successfully!")


if __name__ == "__main__":
    create_database()
