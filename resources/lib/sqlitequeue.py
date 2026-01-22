# -*- coding: utf-8 -*-
"""
SQLite-based persistent queue for offline operation.
"""
import json
import logging
import os
import sqlite3
import threading

import xbmcvfs

logger = logging.getLogger(__name__)


class SqliteQueue:
    """
    Thread-safe persistent queue using SQLite.
    
    Allows scrobble events to be queued when offline and
    processed when connectivity is restored.
    """
    
    def __init__(self):
        addon_data = xbmcvfs.translatePath("special://userdata/addon_data/script.simkl/")
        if not os.path.exists(addon_data):
            os.makedirs(addon_data)
        
        self._db_path = os.path.join(addon_data, "queue.db")
        self._lock = threading.Lock()
        self._init_db()
    
    def _init_db(self):
        """Initialize the database schema."""
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS queue (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        data TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.commit()
            finally:
                conn.close()
    
    def append(self, data):
        """
        Add item to the queue.
        
        Args:
            data: dict to store (will be JSON serialized)
        """
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO queue (data) VALUES (?)",
                    (json.dumps(data),)
                )
                conn.commit()
            finally:
                conn.close()
    
    def get(self):
        """
        Get and remove the oldest item from the queue.
        
        Returns:
            dict or None if queue is empty
        """
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT id, data FROM queue ORDER BY id ASC LIMIT 1")
                row = cursor.fetchone()
                
                if row:
                    item_id, data = row
                    cursor.execute("DELETE FROM queue WHERE id = ?", (item_id,))
                    conn.commit()
                    return json.loads(data)
                
                return None
            finally:
                conn.close()
    
    def peek(self):
        """
        Look at the oldest item without removing it.
        
        Returns:
            dict or None if queue is empty
        """
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT data FROM queue ORDER BY id ASC LIMIT 1")
                row = cursor.fetchone()
                
                if row:
                    return json.loads(row[0])
                return None
            finally:
                conn.close()
    
    def __len__(self):
        """Get the number of items in the queue."""
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM queue")
                return cursor.fetchone()[0]
            finally:
                conn.close()
    
    def purge(self):
        """Remove all items from the queue."""
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM queue")
                conn.commit()
                logger.debug("Queue purged")
            finally:
                conn.close()
    
    def get_all(self):
        """
        Get all items without removing them.
        
        Returns:
            list of dicts
        """
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.cursor()
                cursor.execute("SELECT data FROM queue ORDER BY id ASC")
                return [json.loads(row[0]) for row in cursor.fetchall()]
            finally:
                conn.close()
