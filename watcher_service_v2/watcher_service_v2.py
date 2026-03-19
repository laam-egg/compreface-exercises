import os
import time
import hashlib
import sqlite3
import requests
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from dotenv import load_dotenv
load_dotenv()

# =========================
# CONFIGURATION
# =========================
COMPRE_FACE_API_KEY = os.getenv("COMPRE_FACE_API_KEY", "")
if not COMPRE_FACE_API_KEY:
    raise RuntimeError("No COMPRE_FACE_API_KEY defined")
BASE_URL = "http://localhost:8000/api/v1/recognition"
GALLERY_PATH = r"C:\Users\Admin\Documents\DEV_TRAINING\20260319\gallery"
DB_PATH = "uploaded_images.db"

DET_PROB_THRESHOLD = 0.8

# =========================
# DATABASE SETUP
# =========================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS uploaded_images (
            hash TEXT PRIMARY KEY,
            file_path TEXT,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def is_uploaded(file_hash):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM uploaded_images WHERE hash=?", (file_hash,))
    result = cursor.fetchone()
    conn.close()
    return result is not None


def mark_uploaded(file_hash, file_path):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO uploaded_images (hash, file_path) VALUES (?, ?)",
        (file_hash, file_path)
    )
    conn.commit()
    conn.close()


# =========================
# HASHING
# =========================
def compute_hash(file_path):
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


# =========================
# API FUNCTIONS
# =========================
def create_subject(subject_name):
    url = f"{BASE_URL}/subjects"
    headers = {
        "Content-Type": "application/json",
        "x-api-key": COMPRE_FACE_API_KEY
    }
    data = {"subject": subject_name}

    response = requests.post(url, json=data, headers=headers)

    if response.status_code in (200, 201):
        print(f"[INFO] Subject created: {subject_name}")
    else:
        print(f"[INFO] Subject may already exist: {subject_name}")


def upload_face(subject_name, file_path):
    url = f"{BASE_URL}/faces"
    headers = {
        "x-api-key": COMPRE_FACE_API_KEY
    }
    params = {
        "subject": subject_name,
        "det_prob_threshold": DET_PROB_THRESHOLD
    }

    with open(file_path, "rb") as f:
        files = {"file": f}
        response = requests.post(url, headers=headers, params=params, files=files)

    if response.status_code in (200, 201):
        print(f"[SUCCESS] Uploaded {file_path} → {subject_name}")
        return True
    else:
        print(f"[ERROR] Upload failed: {file_path} ({response.text})")
        return False


# =========================
# FILE WATCHER
# =========================
class ImageHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return

        file_path = event.src_path

        if not file_path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            return

        print(f"[WAIT FILE WRITE] {file_path}")
        # Wait to ensure file is fully written
        time.sleep(2)
        print(f"[PROCESSING] {file_path}")

        try:
            file_hash = compute_hash(file_path)
        except Exception as e:
            print(f"[ERROR] Failed to hash file: {e}")
            return

        # Check duplicate
        if is_uploaded(file_hash):
            print(f"[SKIP] Already uploaded: {file_path}")
            return

        filename = os.path.basename(file_path)
        subject_name = os.path.splitext(filename)[0]

        create_subject(subject_name)

        success = upload_face(subject_name, file_path)

        if success:
            mark_uploaded(file_hash, file_path)


# =========================
# MAIN
# =========================
def main():
    if not os.path.exists(GALLERY_PATH):
        print(f"[ERROR] Folder does not exist: {GALLERY_PATH}")
        return

    init_db()

    event_handler = ImageHandler()
    observer = Observer()
    observer.schedule(event_handler, GALLERY_PATH, recursive=False)

    print(f"[INFO] Watching folder: {GALLERY_PATH}")
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print("\n[INFO] Stopped.")

    observer.join()


if __name__ == "__main__":
    main()