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
SIMILARITY_THRESHOLD = 0.7

# =========================
# DATABASE
# =========================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS uploaded_images (
            hash TEXT PRIMARY KEY,
            file_path TEXT,
            subject TEXT,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def is_uploaded(file_hash):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT 1 FROM uploaded_images WHERE hash=?", (file_hash,))
    result = c.fetchone()
    conn.close()
    return result is not None


def mark_uploaded(file_hash, file_path, subject):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT OR IGNORE INTO uploaded_images (hash, file_path, subject) VALUES (?, ?, ?)",
        (file_hash, file_path, subject)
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
# COMPRE FACE API
# =========================
def recognize_face(file_path):
    url = f"{BASE_URL}/recognize"
    headers = {"x-api-key": COMPRE_FACE_API_KEY}
    params = {
        "limit": 1,
        "prediction_count": 1,
        "det_prob_threshold": DET_PROB_THRESHOLD
    }

    with open(file_path, "rb") as f:
        response = requests.post(url, headers=headers, params=params, files={"file": f})

    if response.status_code != 200:
        print(f"[ERROR] Recognition failed: {response.text}")
        return None, 0

    data = response.json()

    if not data.get("result"):
        return None, 0

    face = data["result"][0]

    if not face.get("subjects"):
        return None, 0

    best = face["subjects"][0]
    return best.get("subject"), best.get("similarity", 0)


def create_subject(subject):
    url = f"{BASE_URL}/subjects"
    headers = {
        "Content-Type": "application/json",
        "x-api-key": COMPRE_FACE_API_KEY
    }

    requests.post(url, json={"subject": subject}, headers=headers)


def upload_face(subject, file_path):
    url = f"{BASE_URL}/faces"
    headers = {"x-api-key": COMPRE_FACE_API_KEY}
    params = {
        "subject": subject,
        "det_prob_threshold": DET_PROB_THRESHOLD
    }

    with open(file_path, "rb") as f:
        response = requests.post(url, headers=headers, params=params, files={"file": f})

    return response.status_code in (200, 201)


# =========================
# HANDLER
# =========================
class ImageHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return

        file_path = event.src_path

        if not file_path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            return

        time.sleep(1)

        print(f"\n[NEW] {file_path}")

        # 1. HASH CHECK
        try:
            file_hash = compute_hash(file_path)
        except Exception as e:
            print(f"[ERROR] Hashing failed: {e}")
            return

        if is_uploaded(file_hash):
            print("[SKIP] Duplicate file")
            return

        # 2. RECOGNITION
        subject, similarity = recognize_face(file_path)

        if subject and similarity >= SIMILARITY_THRESHOLD:
            chosen_subject = subject
            print(f"[MATCH] {subject} ({similarity:.2f})")
        else:
            filename = os.path.basename(file_path)
            chosen_subject = os.path.splitext(filename)[0]
            print(f"[NEW SUBJECT] {chosen_subject} (similarity={similarity:.2f})")

            create_subject(chosen_subject)

        # 3. UPLOAD
        success = upload_face(chosen_subject, file_path)

        if success:
            print(f"[UPLOADED] → {chosen_subject}")
            mark_uploaded(file_hash, file_path, chosen_subject)
        else:
            print("[ERROR] Upload failed")


# =========================
# MAIN
# =========================
def main():
    if not os.path.exists(GALLERY_PATH):
        print(f"[ERROR] Folder not found: {GALLERY_PATH}")
        return

    init_db()

    observer = Observer()
    observer.schedule(ImageHandler(), GALLERY_PATH, recursive=False)

    print(f"[WATCHING] {GALLERY_PATH}")
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print("\n[STOPPED]")

    observer.join()


if __name__ == "__main__":
    main()