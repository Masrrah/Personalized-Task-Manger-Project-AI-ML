import sqlite3
from pathlib import Path
from typing import List, Dict, Any, Optional

DB_PATH = Path(__file__).with_name("task_manager.db")


def get_connection() -> sqlite3.Connection:
    """Get database connection with Row factory for better data access."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def dict_from_row(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert sqlite3.Row to dictionary."""
    return dict(row) if row else {}


def init_db() -> None:
    """Initialize database with all required tables and indexes."""
    conn = get_connection()
    cur = conn.cursor()

    # Create tables (without scheduled columns in initial schema)
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            task_id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            category TEXT CHECK(category IN ('study', 'work', 'personal', 'fitness', 'other')) NOT NULL,
            difficulty INTEGER CHECK(difficulty BETWEEN 1 AND 5),
            importance INTEGER CHECK(importance BETWEEN 1 AND 5),
            due_date DATE NOT NULL,
            due_time TIME DEFAULT '23:59',
            predicted_duration INTEGER,
            actual_duration INTEGER,
            priority TEXT CHECK(priority IN ('High', 'Medium', 'Low')),
            status TEXT CHECK(status IN ('Pending', 'In Progress', 'Completed', 'Cancelled')) DEFAULT 'Pending',
            time_of_day_preference TEXT CHECK(time_of_day_preference IN ('morning', 'afternoon', 'evening', 'night', 'any')) DEFAULT 'any',
            completed_at DATETIME,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            notes TEXT,
            parent_task_id INTEGER,
            subtask_order INTEGER,
            is_split BOOLEAN DEFAULT 0
        );

        CREATE INDEX IF NOT EXISTS idx_tasks_due_date ON tasks(due_date);
        CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
        CREATE INDEX IF NOT EXISTS idx_tasks_priority ON tasks(priority);
        CREATE INDEX IF NOT EXISTS idx_tasks_category ON tasks(category);

        CREATE TABLE IF NOT EXISTS fixed_blocks (
            block_id INTEGER PRIMARY KEY AUTOINCREMENT,
            block_type TEXT CHECK(block_type IN ('sleep', 'work', 'class', 'exam', 'appointment', 'other')) NOT NULL,
            title TEXT NOT NULL,
            day_of_week INTEGER CHECK(day_of_week BETWEEN 0 AND 6),
            specific_date DATE,
            start_time TIME NOT NULL,
            end_time TIME NOT NULL,
            recurring INTEGER DEFAULT 0,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_fixed_block_type ON fixed_blocks(block_type);
        CREATE INDEX IF NOT EXISTS idx_fixed_specific_date ON fixed_blocks(specific_date);
        CREATE INDEX IF NOT EXISTS idx_fixed_day_of_week ON fixed_blocks(day_of_week);

        CREATE TABLE IF NOT EXISTS mood_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            date DATE NOT NULL UNIQUE,
            mood_score INTEGER CHECK(mood_score BETWEEN 1 AND 5) NOT NULL,
            energy_level INTEGER CHECK(energy_level BETWEEN 1 AND 5),
            stress_level INTEGER CHECK(stress_level BETWEEN 1 AND 5),
            tasks_completed INTEGER DEFAULT 0,
            tasks_total INTEGER DEFAULT 0,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_mood_logs_date ON mood_logs(date);

        CREATE TABLE IF NOT EXISTS user_settings (
            setting_id INTEGER PRIMARY KEY AUTOINCREMENT,
            work_start_time TIME DEFAULT '09:00',
            work_end_time TIME DEFAULT '17:00',
            sleep_start_time TIME DEFAULT '23:00',
            sleep_end_time TIME DEFAULT '07:00',
            preferred_break_duration INTEGER DEFAULT 10,
            task_split_threshold INTEGER DEFAULT 90,
            enable_mood_based_scheduling INTEGER DEFAULT 1,
            productive_hours_start TIME DEFAULT '14:00',
            productive_hours_end TIME DEFAULT '17:00',
            exam_buffer_hours INTEGER DEFAULT 24,
            min_break_between_tasks INTEGER DEFAULT 10,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # Safe migrations
    try:
        cur.execute("PRAGMA table_info(tasks)")
        columns = [row["name"] for row in cur.fetchall()]

        # Add new columns one by one if they don't exist
        if "scheduled_date" not in columns:
            print("Adding scheduled_date column...")
            cur.execute("ALTER TABLE tasks ADD COLUMN scheduled_date DATE")

        if "scheduled_start_time" not in columns:
            print("Adding scheduled_start_time column...")
            cur.execute("ALTER TABLE tasks ADD COLUMN scheduled_start_time TIME")

        if "scheduled_end_time" not in columns:
            print("Adding scheduled_end_time column...")
            cur.execute("ALTER TABLE tasks ADD COLUMN scheduled_end_time TIME")

        # Task-splitting columns
        if "parent_task_id" not in columns:
            print("Adding parent_task_id column...")
            cur.execute("ALTER TABLE tasks ADD COLUMN parent_task_id INTEGER REFERENCES tasks(task_id)")

        if "subtask_order" not in columns:
            print("Adding subtask_order column...")
            cur.execute("ALTER TABLE tasks ADD COLUMN subtask_order INTEGER")

        if "is_split" not in columns:
            print("Adding is_split column...")
            cur.execute("ALTER TABLE tasks ADD COLUMN is_split BOOLEAN DEFAULT 0")

        # Create index for scheduled_date if it doesn't exist
        cur.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type='index' AND name='idx_tasks_scheduled_date'
        """
        )
        if not cur.fetchone():
            print("Creating scheduled_date index...")
            cur.execute("CREATE INDEX idx_tasks_scheduled_date ON tasks(scheduled_date)")

        conn.commit()
        print("✅ Database migration successful!")
    
    except Exception as e:
        print(f"⚠️ Migration error: {e}")
        conn.rollback()

    finally:
        conn.close()

# TASK FUNCTIONS

def add_task(
    title: str,
    description: str,
    category: str,
    difficulty: int,
    importance: int,
    due_date: str,
    due_time: str,
    predicted_duration: int,
    priority: str,
    time_of_day_preference: str = "any",
    notes: str = "",
) -> int:
    """Add a new task to the database."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO tasks (
            title, description, category,
            difficulty, importance,
            due_date, due_time,
            predicted_duration, priority, status,
            time_of_day_preference, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?)
        """,
        (
            title,
            description,
            category,
            difficulty,
            importance,
            due_date,
            due_time,
            predicted_duration,
            priority,
            time_of_day_preference,
            notes,
        ),
    )

    task_id = cur.lastrowid
    conn.commit()
    conn.close()
    return task_id


def schedule_task(
    task_id: int,
    scheduled_date: str,
    scheduled_start_time: str,
    scheduled_end_time: str
) -> bool:
    """Schedule a task at a specific time slot."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        UPDATE tasks
        SET scheduled_date = ?,
            scheduled_start_time = ?,
            scheduled_end_time = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE task_id = ?
        """,
        (scheduled_date, scheduled_start_time, scheduled_end_time, task_id)
    )

    success = cur.rowcount > 0
    conn.commit()
    conn.close()
    return success


def unschedule_task(task_id: int) -> bool:
    """Remove scheduling information from a task."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        UPDATE tasks
        SET scheduled_date = NULL,
            scheduled_start_time = NULL,
            scheduled_end_time = NULL,
            updated_at = CURRENT_TIMESTAMP
        WHERE task_id = ?
        """,
        (task_id,)
    )

    success = cur.rowcount > 0
    conn.commit()
    conn.close()
    return success


def get_tasks(status: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Get all tasks, optionally filtered by status.
    Returns list of dictionaries for easier access.
    """
    conn = get_connection()
    cur = conn.cursor()

    if status:
        cur.execute(
            """
            SELECT *
            FROM tasks
            WHERE status = ?
            ORDER BY
                due_date ASC,
                COALESCE(due_time, '23:59') ASC,
                CASE priority
                    WHEN 'High' THEN 0
                    WHEN 'Medium' THEN 1
                    WHEN 'Low' THEN 2
                    ELSE 3
                END
            """,
            (status,),
        )
    else:
        cur.execute(
            """
            SELECT *
            FROM tasks
            ORDER BY
                status != 'Pending',
                due_date ASC,
                COALESCE(due_time, '23:59') ASC,
                CASE priority
                    WHEN 'High' THEN 0
                    WHEN 'Medium' THEN 1
                    WHEN 'Low' THEN 2
                    ELSE 3
                END
            """
        )

    rows = cur.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_scheduled_tasks_for_date(date_str: str) -> List[Dict[str, Any]]:
    """Get all scheduled tasks for a specific date."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT *
        FROM tasks
        WHERE scheduled_date = ?
        AND status = 'Pending'
        ORDER BY scheduled_start_time
        """,
        (date_str,)
    )

    rows = cur.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_task_by_id(task_id: int) -> Optional[Dict[str, Any]]:
    """Get a single task by ID."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def update_task_status(task_id: int, new_status: str) -> bool:
    """Update task status and set completed_at if status is Completed."""
    conn = get_connection()
    cur = conn.cursor()

    if new_status == 'Completed':
        cur.execute(
            """
            UPDATE tasks
            SET status = ?, 
                completed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE task_id = ?
            """,
            (new_status, task_id),
        )
    else:
        cur.execute(
            """
            UPDATE tasks
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE task_id = ?
            """,
            (new_status, task_id),
        )

    success = cur.rowcount > 0
    conn.commit()
    conn.close()
    return success


def update_task(
    task_id: int,
    title: Optional[str] = None,
    description: Optional[str] = None,
    category: Optional[str] = None,
    difficulty: Optional[int] = None,
    importance: Optional[int] = None,
    due_date: Optional[str] = None,
    due_time: Optional[str] = None,
    notes: Optional[str] = None,
) -> bool:
    """Update task fields. Only updates provided fields."""
    updates = []
    values = []

    if title is not None:
        updates.append("title = ?")
        values.append(title)
    if description is not None:
        updates.append("description = ?")
        values.append(description)
    if category is not None:
        updates.append("category = ?")
        values.append(category)
    if difficulty is not None:
        updates.append("difficulty = ?")
        values.append(difficulty)
    if importance is not None:
        updates.append("importance = ?")
        values.append(importance)
    if due_date is not None:
        updates.append("due_date = ?")
        values.append(due_date)
    if due_time is not None:
        updates.append("due_time = ?")
        values.append(due_time)
    if notes is not None:
        updates.append("notes = ?")
        values.append(notes)

    if not updates:
        return False

    updates.append("updated_at = CURRENT_TIMESTAMP")
    values.append(task_id)

    conn = get_connection()
    cur = conn.cursor()

    query = f"UPDATE tasks SET {', '.join(updates)} WHERE task_id = ?"
    cur.execute(query, values)

    success = cur.rowcount > 0
    conn.commit()
    conn.close()
    return success


def delete_task(task_id: int) -> bool:
    """Delete a task by ID.

    If you are using task-splitting, this will delete any sub-tasks as well.
    """
    return delete_task_and_subtasks(task_id)


def _delete_task_raw(task_id: int) -> bool:
    """Raw delete (kept for backward compatibility / internal use)."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks WHERE task_id = ?", (task_id,))
    success = cur.rowcount > 0
    conn.commit()
    conn.close()
    return success


# MOOD LOG FUNCTIONS
def add_mood_log(
    date: str,
    mood_score: int,
    energy_level: int,
    stress_level: int,
    tasks_completed: int = 0,
    tasks_total: int = 0,
    notes: str = "",
) -> bool:
    """Add or update mood log for a specific date."""
    conn = get_connection()
    cur = conn.cursor()

    try:
        cur.execute(
            """
            INSERT OR REPLACE INTO mood_logs (
                date, mood_score, energy_level, stress_level,
                tasks_completed, tasks_total, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                date,
                mood_score,
                energy_level,
                stress_level,
                tasks_completed,
                tasks_total,
                notes,
            ),
        )
        conn.commit()
        return True
    except Exception as e:
        print(f"Error adding mood log: {e}")
        return False
    finally:
        conn.close()


def get_recent_mood_logs(limit: int = 7) -> List[Dict[str, Any]]:
    """Get recent mood logs, sorted by date descending."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT *
        FROM mood_logs
        ORDER BY date DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_mood_log_by_date(date: str) -> Optional[Dict[str, Any]]:
    """Get mood log for a specific date."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM mood_logs WHERE date = ?", (date,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def delete_mood_log(date: str) -> bool:
    """Delete mood log for a specific date."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM mood_logs WHERE date = ?", (date,))
    success = cur.rowcount > 0
    conn.commit()
    conn.close()
    return success


# FIXED BLOCKS FUNCTIONS
def add_fixed_block(
    block_type: str,
    title: str,
    day_of_week: Optional[int],
    specific_date: Optional[str],
    start_time: str,
    end_time: str,
    recurring: bool,
    description: str = "",
) -> int:
    """Add a fixed block to the database."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO fixed_blocks (
            block_type, title, day_of_week, specific_date,
            start_time, end_time, recurring, description
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            block_type,
            title,
            day_of_week,
            specific_date,
            start_time,
            end_time,
            1 if recurring else 0,
            description,
        ),
    )

    block_id = cur.lastrowid
    conn.commit()
    conn.close()
    return block_id


def get_all_fixed_blocks() -> List[Dict[str, Any]]:
    """Get all fixed blocks."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT *
        FROM fixed_blocks
        ORDER BY
            COALESCE(day_of_week, 7),
            specific_date,
            start_time
        """
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_fixed_blocks_for_date(date_str: str) -> List[Dict[str, Any]]:
    """
    Get all fixed blocks for a specific date.
    Converts Python's Monday-first weekday to Sunday-first for database consistency.
    """
    conn = get_connection()
    cur = conn.cursor()
    import datetime as _dt

    d = _dt.date.fromisoformat(date_str)
    python_weekday = d.weekday()  # 0=Monday, 6=Sunday

    # Convert to Sunday-first indexing (0=Sunday, 6=Saturday)
    sunday_first_weekday = (python_weekday + 1) % 7

    cur.execute(
        """
        SELECT *
        FROM fixed_blocks
        WHERE
            (recurring = 1 AND day_of_week = ?)
            OR (recurring = 0 AND specific_date = ?)
        ORDER BY start_time
        """,
        (sunday_first_weekday, date_str),
    )

    rows = cur.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def delete_fixed_block(block_id: int) -> bool:
    """Delete a fixed block by ID."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM fixed_blocks WHERE block_id = ?", (block_id,))
    success = cur.rowcount > 0
    conn.commit()
    conn.close()
    return success


def delete_all_fixed_blocks() -> int:
    """Delete all fixed blocks. Returns number of deleted blocks."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM fixed_blocks")
    count = cur.rowcount
    conn.commit()
    conn.close()
    return count


# USER SETTINGS FUNCTIONS
def get_user_settings() -> Optional[Dict[str, Any]]:
    """Get user settings. Creates default settings if none exist."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM user_settings LIMIT 1")
    row = cur.fetchone()

    if not row:
        # Create default settings
        cur.execute("INSERT INTO user_settings DEFAULT VALUES")
        conn.commit()
        cur.execute("SELECT * FROM user_settings LIMIT 1")
        row = cur.fetchone()

    conn.close()
    return dict(row) if row else None


def update_user_settings(
    work_start_time: Optional[str] = None,
    work_end_time: Optional[str] = None,
    sleep_start_time: Optional[str] = None,
    sleep_end_time: Optional[str] = None,
    preferred_break_duration: Optional[int] = None,
    task_split_threshold: Optional[int] = None,
    productive_hours_start: Optional[str] = None,
    productive_hours_end: Optional[str] = None,
    exam_buffer_hours: Optional[int] = None,
    min_break_between_tasks: Optional[int] = None,
    enable_mood_based_scheduling: Optional[int] = None
) -> bool:
    """
    Update user settings. Only updates provided fields.
    
    Args:
        work_start_time: Work start time (HH:MM format)
        work_end_time: Work end time (HH:MM format)
        sleep_start_time: Sleep start time (HH:MM format)
        sleep_end_time: Wake up time (HH:MM format)
        preferred_break_duration: Break duration in minutes
        task_split_threshold: Task splitting threshold in minutes
        productive_hours_start: Peak productivity start (HH:MM)
        productive_hours_end: Peak productivity end (HH:MM)
        exam_buffer_hours: Hours before exam to keep clear
        min_break_between_tasks: Minimum break between tasks
        enable_mood_based_scheduling: 1=enabled, 0=disabled
    
    Returns:
        True if update successful, False otherwise
    """
    updates = []
    values = []

    if work_start_time is not None:
        updates.append("work_start_time = ?")
        values.append(work_start_time)
    if work_end_time is not None:
        updates.append("work_end_time = ?")
        values.append(work_end_time)
    if sleep_start_time is not None:
        updates.append("sleep_start_time = ?")
        values.append(sleep_start_time)
    if sleep_end_time is not None:
        updates.append("sleep_end_time = ?")
        values.append(sleep_end_time)
    if preferred_break_duration is not None:
        updates.append("preferred_break_duration = ?")
        values.append(preferred_break_duration)
    if task_split_threshold is not None:
        updates.append("task_split_threshold = ?")
        values.append(task_split_threshold)
    if productive_hours_start is not None:
        updates.append("productive_hours_start = ?")
        values.append(productive_hours_start)
    if productive_hours_end is not None:
        updates.append("productive_hours_end = ?")
        values.append(productive_hours_end)
    if exam_buffer_hours is not None:
        updates.append("exam_buffer_hours = ?")
        values.append(exam_buffer_hours)
    if min_break_between_tasks is not None:
        updates.append("min_break_between_tasks = ?")
        values.append(min_break_between_tasks)
    if enable_mood_based_scheduling is not None:
        updates.append("enable_mood_based_scheduling = ?")
        values.append(enable_mood_based_scheduling)

    if not updates:
        return False

    updates.append("updated_at = CURRENT_TIMESTAMP")

    conn = get_connection()
    cur = conn.cursor()

    # Ensure settings row exists
    cur.execute("SELECT COUNT(*) as count FROM user_settings")
    count = cur.fetchone()["count"]

    if count == 0:
        cur.execute("INSERT INTO user_settings DEFAULT VALUES")

    query = f"UPDATE user_settings SET {', '.join(updates)}"
    cur.execute(query, values)

    conn.commit()
    conn.close()
    return True

# ANALYTICS & STATISTICS
def get_task_statistics() -> Dict[str, Any]:
    """Get task completion statistics."""
    conn = get_connection()
    cur = conn.cursor()

    stats = {}

    # Total tasks
    cur.execute("SELECT COUNT(*) as count FROM tasks")
    stats["total_tasks"] = cur.fetchone()["count"]

    # Tasks by status
    cur.execute(
        """
        SELECT status, COUNT(*) as count 
        FROM tasks 
        GROUP BY status
    """
    )
    stats["by_status"] = {row["status"]: row["count"] for row in cur.fetchall()}

    # Tasks by priority
    cur.execute(
        """
        SELECT priority, COUNT(*) as count 
        FROM tasks 
        GROUP BY priority
    """
    )
    stats["by_priority"] = {row["priority"]: row["count"] for row in cur.fetchall()}

    # Tasks by category
    cur.execute(
        """
        SELECT category, COUNT(*) as count 
        FROM tasks 
        GROUP BY category
    """
    )
    stats["by_category"] = {row["category"]: row["count"] for row in cur.fetchall()}

    # Completion rate
    completed = stats["by_status"].get("Completed", 0)
    total = stats["total_tasks"]
    stats["completion_rate"] = (completed / total * 100) if total > 0 else 0

    conn.close()
    return stats


def get_mood_statistics(days: int = 30) -> Dict[str, Any]:
    """Get mood statistics for the last N days."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT 
            AVG(mood_score) as avg_mood,
            AVG(energy_level) as avg_energy,
            AVG(stress_level) as avg_stress,
            COALESCE(SUM(tasks_completed), 0) as total_completed,
            COALESCE(SUM(tasks_total), 0) as total_planned,
            COUNT(*) as days_logged
        FROM mood_logs
        WHERE date >= date('now', '-' || ? || ' days')
    """,
        (days,),
    )

    row = cur.fetchone()
    conn.close()

    result = dict(row) if row else {}

    # Calculate completion rate
    if result.get("total_planned", 0) > 0:
        result["completion_rate"] = result["total_completed"] / result["total_planned"] * 100
    else:
        result["completion_rate"] = 0

    return result


# TASK SPLITTING FUNCTIONS
def add_subtask(
    title: str,
    description: str,
    category: str,
    difficulty: int,
    importance: int,
    due_date: str,
    due_time: str,
    predicted_duration: int,
    priority: str,
    parent_task_id: int,
    subtask_order: int,
    time_of_day_preference: str = "any",
    notes: str = "",
) -> int:
    """Add a sub-task linked to a parent task."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO tasks (
            title, description, category,
            difficulty, importance,
            due_date, due_time,
            predicted_duration, priority, status,
            time_of_day_preference, notes,
            parent_task_id, subtask_order
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?, ?)
        """,
        (
            title,
            description,
            category,
            difficulty,
            importance,
            due_date,
            due_time,
            predicted_duration,
            priority,
            time_of_day_preference,
            notes,
            parent_task_id,
            subtask_order,
        ),
    )

    subtask_id = cur.lastrowid
    conn.commit()
    conn.close()
    return subtask_id


def mark_task_as_split(task_id: int) -> bool:
    """Mark a task as split into sub-tasks."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        UPDATE tasks
        SET is_split = 1,
            status = 'In Progress',
            updated_at = CURRENT_TIMESTAMP
        WHERE task_id = ?
        """,
        (task_id,),
    )

    success = cur.rowcount > 0
    conn.commit()
    conn.close()
    return success


def get_subtasks(parent_task_id: int) -> List[Dict[str, Any]]:
    """Get all sub-tasks for a parent task, ordered by subtask_order."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT *
        FROM tasks
        WHERE parent_task_id = ?
        ORDER BY subtask_order ASC, task_id ASC
        """,
        (parent_task_id,),
    )

    rows = cur.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_parent_task(subtask_id: int) -> Optional[Dict[str, Any]]:
    """Get the parent task for a given sub-task."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT p.*
        FROM tasks s
        JOIN tasks p ON s.parent_task_id = p.task_id
        WHERE s.task_id = ?
        """,
        (subtask_id,),
    )

    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def update_parent_progress(parent_task_id: int) -> bool:
    """Update parent task status based on sub-task completion."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT COUNT(*) as total,
               COALESCE(SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END), 0) as completed
        FROM tasks
        WHERE parent_task_id = ?
        """,
        (parent_task_id,),
    )

    result = cur.fetchone()
    total = result["total"] if result else 0
    completed = result["completed"] if result else 0

    if total > 0 and completed == total:
        cur.execute(
            """
            UPDATE tasks
            SET status = 'Completed',
                completed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE task_id = ?
            """,
            (parent_task_id,),
        )
    elif completed > 0:
        cur.execute(
            """
            UPDATE tasks
            SET status = 'In Progress',
                updated_at = CURRENT_TIMESTAMP
            WHERE task_id = ?
            """,
            (parent_task_id,),
        )

    conn.commit()
    conn.close()
    return True


def delete_task_and_subtasks(task_id: int) -> bool:
    """Delete a task and all its sub-tasks (manual cascading delete)."""
    conn = get_connection()
    cur = conn.cursor()

    # Determine if this is a subtask so we can update parent progress afterwards
    cur.execute("SELECT parent_task_id FROM tasks WHERE task_id = ?", (task_id,))
    row = cur.fetchone()
    parent_id = row["parent_task_id"] if row else None

    # Delete subtasks first (if any), then the task itself
    cur.execute("DELETE FROM tasks WHERE parent_task_id = ?", (task_id,))
    cur.execute("DELETE FROM tasks WHERE task_id = ?", (task_id,))
    success = cur.rowcount > 0

    conn.commit()
    conn.close()

    if parent_id:
        update_parent_progress(parent_id)

    return success


def update_actual_duration(task_id: int, actual_duration: int) -> bool:
    """Update the actual duration when task is completed."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        UPDATE tasks
        SET actual_duration = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE task_id = ?
        """,
        (actual_duration, task_id),
    )

    success = cur.rowcount > 0
    conn.commit()
    conn.close()
    return success


def get_tasks_with_actual_duration() -> List[Dict[str, Any]]:
    """Get all completed tasks that have both predicted and actual duration."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT *
        FROM tasks
        WHERE status = 'Completed'
          AND predicted_duration IS NOT NULL
          AND actual_duration IS NOT NULL
          AND parent_task_id IS NULL
        ORDER BY completed_at DESC
        """
    )

    rows = cur.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def calculate_mae() -> Dict[str, Any]:
    """Calculate Mean Absolute Error (and RMSE) for duration predictions."""
    tasks = get_tasks_with_actual_duration()

    if not tasks:
        return {
            "mae": 0,
            "rmse": 0,
            "sample_count": 0,
            "avg_predicted": 0,
            "avg_actual": 0,
            "predictions": [],
        }

    predictions: List[Dict[str, Any]] = []
    squared_errors: List[float] = []
    absolute_errors: List[float] = []

    for task in tasks:
        predicted = task["predicted_duration"]
        actual = task["actual_duration"]
        error = abs(predicted - actual)
        squared_error = (predicted - actual) ** 2

        predictions.append(
            {
                "task_id": task["task_id"],
                "title": task["title"],
                "predicted": predicted,
                "actual": actual,
                "error": error,
                "error_pct": (error / actual * 100) if actual > 0 else 0,
            }
        )

        absolute_errors.append(error)
        squared_errors.append(squared_error)

    mae = sum(absolute_errors) / len(absolute_errors)
    rmse = (sum(squared_errors) / len(squared_errors)) ** 0.5
    avg_predicted = sum(t["predicted_duration"] for t in tasks) / len(tasks)
    avg_actual = sum(t["actual_duration"] for t in tasks) / len(tasks)

    return {
        "mae": mae,
        "rmse": rmse,
        "sample_count": len(tasks),
        "avg_predicted": avg_predicted,
        "avg_actual": avg_actual,
        "predictions": predictions,
    }


def get_task_with_subtasks(task_id: int) -> Optional[Dict[str, Any]]:
    """Get a task along with all its sub-tasks."""
    task = get_task_by_id(task_id)
    if not task:
        return None

    subtasks = get_subtasks(task_id)

    if subtasks:
        completed = sum(1 for st in subtasks if st["status"] == "Completed")
        progress = (completed / len(subtasks)) * 100
    else:
        progress = 100 if task["status"] == "Completed" else 0

    return {
        "task": task,
        "subtasks": subtasks,
        "is_parent": len(subtasks) > 0,
        "completion_progress": progress,
    }


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at: {DB_PATH}")
    print(f"Task statistics: {get_task_statistics()}")
    print(f"Mood statistics: {get_mood_statistics()}")
