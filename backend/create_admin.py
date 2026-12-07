
import sqlite3
import os
from getpass import getpass
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "mplads.db")

print("=== MPLADS AI - Create Admin Account ===")

email = input("Enter Admin Email: ").strip().lower()
password = getpass("Enter Admin Password: ")
confirm_password = getpass("Confirm Admin Password: ")

if not email or len(password) < 8:
    print("Email is required and password must be at least 8 characters.")
    raise SystemExit

if password != confirm_password:
    print("Passwords do not match.")
    raise SystemExit

password_hash = generate_password_hash(password)

connection = sqlite3.connect(DATABASE_PATH)
cursor = connection.cursor()

try:
    cursor.execute("""
        INSERT INTO users (email, password_hash, role, status)
        VALUES (?, ?, 'admin', 'approved')
    """, (email, password_hash))

    connection.commit()
    print("Admin account created successfully!")

except sqlite3.IntegrityError:
    print("This email is already registered.")

finally:
    connection.close()
