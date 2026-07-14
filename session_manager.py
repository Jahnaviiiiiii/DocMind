import os
import json
import uuid
import shutil
from datetime import datetime

MEMORY_DIR = "memory"
SESSIONS_FILE = os.path.join(MEMORY_DIR, "sessions.json")
OLD_HISTORY_FILE = os.path.join(MEMORY_DIR, "chat_history.json")

class SessionManager:
    def __init__(self):
        # Create memory directory if it doesn't exist
        os.makedirs(MEMORY_DIR, exist_ok=True)
        self.initialize_registry()
        self.migrate_old_history()

    def initialize_registry(self):
        """Initializes the sessions registry if it does not exist."""
        if not os.path.exists(SESSIONS_FILE):
            default_data = {
                "active_session_id": None,
                "sessions": []
            }
            self.write_registry(default_data)

    def read_registry(self):
        """Reads the sessions registry."""
        try:
            with open(SESSIONS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {"active_session_id": None, "sessions": []}

    def write_registry(self, data):
        """Writes the sessions registry."""
        with open(SESSIONS_FILE, "w") as f:
            json.dump(data, f, indent=4)

    def get_all_sessions(self):
        """Returns a list of all session metadata."""
        return self.read_registry().get("sessions", [])

    def get_active_session_id(self):
        """Gets the currently active session ID. Creates a default one if none exists."""
        registry = self.read_registry()
        active_id = registry.get("active_session_id")
        sessions = registry.get("sessions", [])

        # If there is no active session or sessions list is empty, create a default one
        if not active_id or not any(s["id"] == active_id for s in sessions):
            if sessions:
                active_id = sessions[0]["id"]
                registry["active_session_id"] = active_id
                self.write_registry(registry)
            else:
                active_id = self.create_session("Default Research Session")
        return active_id

    def set_active_session_id(self, session_id):
        """Sets the active session ID."""
        registry = self.read_registry()
        registry["active_session_id"] = session_id
        self.write_registry(registry)

    def create_session(self, name):
        """Creates a new session and returns its ID."""
        session_id = str(uuid.uuid4())
        registry = self.read_registry()

        new_session = {
            "id": session_id,
            "name": name,
            "created_at": datetime.now().isoformat(),
            "uploaded_pdfs": []
        }

        registry["sessions"].append(new_session)
        registry["active_session_id"] = session_id
        self.write_registry(registry)

        # Create session-specific folder
        session_dir = self.get_session_dir(session_id)
        os.makedirs(session_dir, exist_ok=True)
        
        # Initialize chat history file for this session
        self.write_chat_history(session_id, [])

        return session_id

    def rename_session(self, session_id, new_name):
        """Renames an existing session."""
        registry = self.read_registry()
        for session in registry.get("sessions", []):
            if session["id"] == session_id:
                session["name"] = new_name
                break
        self.write_registry(registry)

    def delete_session(self, session_id):
        """Deletes a session and its files."""
        registry = self.read_registry()
        registry["sessions"] = [s for s in registry["sessions"] if s["id"] != session_id]

        if registry["active_session_id"] == session_id:
            if registry["sessions"]:
                registry["active_session_id"] = registry["sessions"][0]["id"]
            else:
                registry["active_session_id"] = None

        self.write_registry(registry)

        # Delete session directory
        session_dir = self.get_session_dir(session_id)
        if os.path.exists(session_dir):
            shutil.rmtree(session_dir)

        # Ensure we always have at least one active session
        self.get_active_session_id()

    def get_session_dir(self, session_id):
        """Gets path to session directory."""
        return os.path.join(MEMORY_DIR, "sessions", session_id)

    def get_vector_store_path(self, session_id):
        """Gets path to session FAISS vector store folder."""
        return os.path.join(self.get_session_dir(session_id), "vector_store")

    def get_chat_history(self, session_id):
        """Loads and returns the chat history for a session."""
        history_path = os.path.join(self.get_session_dir(session_id), "chat_history.json")
        if not os.path.exists(history_path):
            return []
        try:
            with open(history_path, "r") as f:
                return json.load(f)
        except Exception:
            return []

    def write_chat_history(self, session_id, history):
        """Writes the chat history for a session."""
        history_path = os.path.join(self.get_session_dir(session_id), "chat_history.json")
        os.makedirs(os.path.dirname(history_path), exist_ok=True)
        with open(history_path, "w") as f:
            json.dump(history, f, indent=4)

    def add_chat_entry(self, session_id, search_mode, question, response, sources, is_report=False):
        """Appends a new chat entry to the session history."""
        history = self.get_chat_history(session_id)
        new_entry = {
            "timestamp": datetime.now().isoformat(),
            "search_mode": search_mode,
            "question": question,
            "response": response,
            "sources": sources or [],
            "is_report": is_report
        }
        history.append(new_entry)
        self.write_chat_history(session_id, history)

    def add_uploaded_pdf(self, session_id, filename):
        """Records an uploaded PDF name in the session metadata."""
        registry = self.read_registry()
        for session in registry.get("sessions", []):
            if session["id"] == session_id:
                if filename not in session["uploaded_pdfs"]:
                    session["uploaded_pdfs"].append(filename)
                break
        self.write_registry(registry)

    def get_session_pdfs(self, session_id):
        """Gets the list of PDFs uploaded in a session."""
        registry = self.read_registry()
        for session in registry.get("sessions", []):
            if session["id"] == session_id:
                return session.get("uploaded_pdfs", [])
        return []

    def migrate_old_history(self):
        """Migrates legacy memory/chat_history.json to a new session format."""
        if os.path.exists(OLD_HISTORY_FILE):
            try:
                with open(OLD_HISTORY_FILE, "r") as f:
                    old_entries = json.load(f)
                
                if old_entries:
                    # Create a default session for legacy data
                    session_id = self.create_session("Imported Research History")
                    new_history = []
                    for entry in old_entries:
                        # Convert old format {"query": ..., "report": ...} to new format
                        new_history.append({
                            "timestamp": datetime.now().isoformat(),
                            "search_mode": "Hybrid Search",
                            "question": entry.get("query", ""),
                            "response": entry.get("report", ""),
                            "sources": [],
                            "is_report": True
                        })
                    self.write_chat_history(session_id, new_history)
                
                # Backup and remove the old file to prevent re-migration
                backup_file = OLD_HISTORY_FILE + ".bak"
                os.rename(OLD_HISTORY_FILE, backup_file)
            except Exception as e:
                print(f"Error migrating legacy chat history: {e}")
