"""SQLite database for persisting user profiles and conversations."""
from __future__ import annotations

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent.parent.parent / "data" / "ai_manager.db"


def init_db() -> None:
    """Initialize SQLite database with required tables."""
    DB_PATH.parent.mkdir(exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # Profiles table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL UNIQUE,
        age INTEGER,
        monthly_income REAL,
        monthly_expenses REAL,
        savings REAL,
        risk_tolerance TEXT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)
    
    # Goals table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS goals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        goal_name TEXT NOT NULL,
        target_amount REAL,
        target_date TEXT,
        priority INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)
    
    # Conversations table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)
    
    conn.commit()
    conn.close()


def save_user(name: str) -> int:
    """Create or get user ID."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM users WHERE name = ?", (name,))
    result = cursor.fetchone()
    
    if result:
        user_id = result[0]
    else:
        cursor.execute("INSERT INTO users (name) VALUES (?)", (name,))
        user_id = cursor.lastrowid
    
    conn.commit()
    conn.close()
    return user_id


def save_profile(user_id: int, age: Optional[int], monthly_income: Optional[float],
                 monthly_expenses: Optional[float], savings: Optional[float],
                 risk_tolerance: Optional[str]) -> None:
    """Save or update user profile."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
    INSERT OR REPLACE INTO profiles 
    (user_id, age, monthly_income, monthly_expenses, savings, risk_tolerance, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    """, (user_id, age, monthly_income, monthly_expenses, savings, risk_tolerance))
    
    conn.commit()
    conn.close()


def save_goal(user_id: int, goal_name: str, target_amount: Optional[float],
              target_date: Optional[str], priority: int) -> None:
    """Save user goal."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
    INSERT INTO goals (user_id, goal_name, target_amount, target_date, priority)
    VALUES (?, ?, ?, ?, ?)
    """, (user_id, goal_name, target_amount, target_date, priority))
    
    conn.commit()
    conn.close()


def save_conversation(user_id: int, role: str, content: str) -> None:
    """Save conversation turn."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
    INSERT INTO conversations (user_id, role, content)
    VALUES (?, ?, ?)
    """, (user_id, role, content))
    
    conn.commit()
    conn.close()


def load_conversations(user_id: int, limit: int = 50) -> list[dict]:
    """Load recent conversations for user."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
    SELECT role, content, created_at FROM conversations
    WHERE user_id = ?
    ORDER BY created_at DESC
    LIMIT ?
    """, (user_id, limit))
    
    rows = cursor.fetchall()
    conn.close()
    
    return [{"role": row[0], "content": row[1], "timestamp": row[2]} for row in reversed(rows)]


def load_profile(user_id: int) -> Optional[dict]:
    """Load user profile."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
    SELECT age, monthly_income, monthly_expenses, savings, risk_tolerance
    FROM profiles WHERE user_id = ?
    """, (user_id,))
    
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return {
            "age": row[0],
            "monthly_income": row[1],
            "monthly_expenses": row[2],
            "savings": row[3],
            "risk_tolerance": row[4]
        }
    return None


def load_goals(user_id: int) -> list[dict]:
    """Load user goals."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
    SELECT goal_name, target_amount, target_date, priority
    FROM goals WHERE user_id = ?
    ORDER BY priority ASC
    """, (user_id,))
    
    rows = cursor.fetchall()
    conn.close()
    
    return [{"name": row[0], "target_amount": row[1], "target_date": row[2], "priority": row[3]} for row in rows]