
import sqlite3
import os
from getpass import getpass
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "mplads.db")

email = input("Enter your new Admin email: ").strip().lower()
password = getpass("Enter your new Admin password: ")
confirm_password = getpass("Confirm your new Admin password: ")

if not email:
    print("Email cannot be empty.")
    exit()

if len(password) < 8:
    print("Password must contain at least 8 characters.")
    exit()

if password != confirm_password:
    print("Passwords do not match.")
    exit()

password_hash = generate_password_hash(password)

connection = sqlite3.connect(DATABASE_PATH)

admin = connection.execute(
    "SELECT id FROM users WHERE role = 'admin'"
).fetchone()

if admin is None:
    print("No Admin account found.")
    connection.close()
    exit()

try:
    connection.execute("""
        UPDATE users
        SET email = ?, password_hash = ?, status = 'approved'
        WHERE role = 'admin'
    """, (email, password_hash))

    connection.commit()
    print("Admin credentials updated successfully!")

except sqlite3.IntegrityError:
    print("This email is already used by another account.")

finally:
    connection.close()
