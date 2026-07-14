import os
import json
from datetime import datetime

MEMORY_DIR = "memory"
OLD_HISTORY_FILE = os.path.join(MEMORY_DIR, "chat_history.json")

def get_history_file_path(session_id):
    """Gets the path to the chat history file for a session."""
    return os.path.join(MEMORY_DIR, "sessions", session_id, "chat_history.json")

def get_chat_history(session_id):
    """Loads and returns the chat history for a session."""
    history_path = get_history_file_path(session_id)
    if not os.path.exists(history_path):
        return []
    try:
        with open(history_path, "r") as f:
            return json.load(f)
    except Exception:
        return []

def write_chat_history(session_id, history):
    """Writes the chat history for a session."""
    history_path = get_history_file_path(session_id)
    os.makedirs(os.path.dirname(history_path), exist_ok=True)
    with open(history_path, "w") as f:
        json.dump(history, f, indent=4)

def add_chat_entry(session_id, search_mode, question, response, sources, is_report=False):
    """Appends a new chat entry to the session history."""
    history = get_chat_history(session_id)
    new_entry = {
        "timestamp": datetime.now().isoformat(),
        "search_mode": search_mode,
        "question": question,
        "response": response,
        "sources": sources or [],
        "is_report": is_report
    }
    history.append(new_entry)
    write_chat_history(session_id, history)

def migrate_old_history(session_manager):
    """Migrates legacy memory/chat_history.json to a new session format."""
    if os.path.exists(OLD_HISTORY_FILE):
        try:
            with open(OLD_HISTORY_FILE, "r") as f:
                old_entries = json.load(f)
            
            if old_entries:
                # Create a default session for legacy data
                session_id = session_manager.create_session("Imported Research History")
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
                write_chat_history(session_id, new_history)
            
            # Backup and remove the old file to prevent re-migration
            backup_file = OLD_HISTORY_FILE + ".bak"
            os.rename(OLD_HISTORY_FILE, backup_file)
        except Exception as e:
            print(f"Error migrating legacy chat history: {e}")
