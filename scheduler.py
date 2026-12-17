from __future__ import annotations

import datetime as dt
from typing import List, Dict, Any, Optional, Tuple

from database import (
    get_tasks,
    get_fixed_blocks_for_date,
    get_scheduled_tasks_for_date,
    get_user_settings,
    get_mood_log_by_date,
)

# Helper functions
def time_to_minutes(time_str: str) -> int:
    """Convert 'HH:MM' to minutes from midnight."""
    h, m = map(int, time_str.split(":"))
    return h * 60 + m


def minutes_to_time(minutes: int) -> str:
    """Convert minutes from midnight back to 'HH:MM'."""
    minutes = max(0, min(minutes, 1439))  # Clamp to 00:00-23:59
    h = minutes // 60
    m = minutes % 60
    return f"{h:02d}:{m:02d}"


def clamp_interval(start: int, end: int, clamp_start: int, clamp_end: int) -> Optional[Tuple[int, int]]:
    """Clamp [start, end] to [clamp_start, clamp_end]. Returns None if no overlap."""
    s = max(start, clamp_start)
    e = min(end, clamp_end)
    if e <= s:
        return None
    return s, e


# Busy intervals calculation
def get_all_busy_intervals(date_str: str, settings: Dict[str, Any]) -> List[Tuple[int, int]]:
    """
    Get all busy time intervals for a date, including:
    - Fixed blocks (classes, appointments, etc.)
    - Already scheduled tasks
    - Sleep time
    
    Returns list of (start_min, end_min) tuples, sorted and merged.
    """
    busy: List[Tuple[int, int]] = []
    
    # Add fixed blocks
    fixed_blocks = get_fixed_blocks_for_date(date_str)
    for fb in fixed_blocks:
        start = fb.get("start_time", "00:00")[:5]
        end = fb.get("end_time", "23:59")[:5]
        start_min = time_to_minutes(start)
        end_min = time_to_minutes(end)
        busy.append((start_min, end_min))
    
    # Add already scheduled tasks
    scheduled_tasks = get_scheduled_tasks_for_date(date_str)
    for task in scheduled_tasks:
        start = task.get("scheduled_start_time", "")
        end = task.get("scheduled_end_time", "")
        if start and end:
            start_min = time_to_minutes(start[:5])
            end_min = time_to_minutes(end[:5])
            busy.append((start_min, end_min))
    
    # Sort and merge overlapping intervals
    if not busy:
        return []
    
    busy.sort()
    merged: List[Tuple[int, int]] = []
    
    for s, e in busy:
        if not merged or s > merged[-1][1]:
            merged.append((s, e))
        else:
            prev_s, prev_e = merged[-1]
            merged[-1] = (prev_s, max(prev_e, e))
    
    return merged


def get_free_slots(date_str: str, settings: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Get all free time slots for a date within work hours.
    
    Returns list of:
    {
        "start_min": int,
        "end_min": int,
        "start_time": "HH:MM",
        "end_time": "HH:MM",
        "duration": minutes
    }
    """
    work_start = settings.get("work_start_time", "09:00")
    work_end = settings.get("work_end_time", "17:00")
    
    work_start_min = time_to_minutes(work_start)
    work_end_min = time_to_minutes(work_end)
    
    busy = get_all_busy_intervals(date_str, settings)
    
    free_slots: List[Dict[str, Any]] = []
    cursor = work_start_min
    
    if not busy:
        # Entire work window is free
        return [{
            "start_min": work_start_min,
            "end_min": work_end_min,
            "start_time": work_start,
            "end_time": work_end,
            "duration": work_end_min - work_start_min,
        }]
    
    # Find gaps between busy intervals
    for (busy_start, busy_end) in busy:
        # Skip if busy interval is outside work hours
        if busy_end <= work_start_min or busy_start >= work_end_min:
            continue
        
        # Clamp busy interval to work hours
        busy_start = max(busy_start, work_start_min)
        busy_end = min(busy_end, work_end_min)
        
        # Add free slot before this busy interval
        if busy_start > cursor:
            free_slots.append({
                "start_min": cursor,
                "end_min": busy_start,
                "start_time": minutes_to_time(cursor),
                "end_time": minutes_to_time(busy_start),
                "duration": busy_start - cursor,
            })
        
        cursor = max(cursor, busy_end)
    
    # Add remaining time after last busy interval
    if cursor < work_end_min:
        free_slots.append({
            "start_min": cursor,
            "end_min": work_end_min,
            "start_time": minutes_to_time(cursor),
            "end_time": minutes_to_time(work_end_min),
            "duration": work_end_min - cursor,
        })
    
    return free_slots


# Slot scoring system
def score_time_slot(
    slot: Dict[str, Any],
    task: Dict[str, Any],
    date_str: str,
    settings: Dict[str, Any],
    mood_log: Optional[Dict[str, Any]]
) -> float:
    """
    Score a time slot for a task based on multiple factors.
    Higher score = better fit.
    
    Factors:
    1. Time of day preference (0-30 points)
    2. Productive hours (0-25 points)
    3. Task priority + urgency (0-20 points)
    4. Mood alignment (0-15 points)
    5. Slot position (0-10 points) - earlier is slightly better
    
    Total: 0-100 points
    """
    score = 0.0
    
    slot_start = slot["start_min"]
    slot_mid = (slot["start_min"] + slot["end_min"]) // 2
    
    # Factor 1: Time of day preference (0-30 points)
    time_pref = task.get("time_of_day_preference", "any")
    
    if time_pref == "morning" and 6*60 <= slot_mid < 12*60:
        score += 30
    elif time_pref == "afternoon" and 12*60 <= slot_mid < 17*60:
        score += 30
    elif time_pref == "evening" and 17*60 <= slot_mid < 21*60:
        score += 30
    elif time_pref == "night" and (slot_mid >= 21*60 or slot_mid < 6*60):
        score += 30
    elif time_pref == "any":
        score += 15  # Neutral
    
    # Factor 2: Productive hours (0-25 points)
    prod_start = settings.get("productive_hours_start", "14:00")
    prod_end = settings.get("productive_hours_end", "17:00")
    prod_start_min = time_to_minutes(prod_start)
    prod_end_min = time_to_minutes(prod_end)
    
    if prod_start_min <= slot_mid <= prod_end_min:
        score += 25
    elif abs(slot_mid - prod_start_min) < 60 or abs(slot_mid - prod_end_min) < 60:
        score += 15  # Near productive hours
    
    # Factor 3: Priority + Urgency (0-20 points)
    priority = task.get("priority", "Medium")
    priority_map = {"High": 20, "Medium": 12, "Low": 8}
    score += priority_map.get(priority, 10)
    
    # Factor 4: Mood alignment (0-15 points)
    if mood_log:
        mood_score = mood_log.get("mood_score", 3)
        energy = mood_log.get("energy_level", 3)
        
        if mood_score >= 4 and energy >= 4:
            # High mood/energy: can handle any task
            score += 15
        elif mood_score <= 2 or energy <= 2:
            # Low mood/energy: prefer shorter, easier tasks
            difficulty = task.get("difficulty", 3)
            if difficulty <= 2:
                score += 15  # Easy task matches low energy
            else:
                score += 5   # Hard task with low energy - not ideal
        else:
            score += 10  # Neutral mood
    else:
        score += 10  # No mood data - neutral
    
    # Factor 5: Slot position (0-10 points)
    # Slight preference for earlier slots (helps with procrastination)
    work_start_min = time_to_minutes(settings.get("work_start_time", "09:00"))
    work_end_min = time_to_minutes(settings.get("work_end_time", "17:00"))
    work_duration = work_end_min - work_start_min
    
    if work_duration > 0:
        position_ratio = (slot_start - work_start_min) / work_duration
        score += 10 * (1 - position_ratio)  # Earlier = higher score
    
    return score

def find_three_best_slots(
    task: Dict[str, Any],
    date_str: str,
    settings: Dict[str, Any],
    mood_log: Optional[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    needed_duration = int(task.get("predicted_duration", 30))
    min_break = int(settings.get("min_break_between_tasks", 10))
    
    import datetime as dt
    due_date_str = task.get("due_date", date_str)
    due_time_str = task.get("due_time", "23:59")
    
    try:
        # Parse due datetime
        due_date = dt.date.fromisoformat(due_date_str)
        due_time_parts = due_time_str.split(":")
        due_time = dt.time(int(due_time_parts[0]), int(due_time_parts[1]))
        due_datetime = dt.datetime.combine(due_date, due_time)
        # Calculate 24 hours before due
        buffer_datetime = due_datetime - dt.timedelta(hours=24)
        # Parse the date we're checking
        check_date = dt.date.fromisoformat(date_str)
        
    except Exception as e:
        # If parsing fails, proceed without buffer (fallback)
        buffer_datetime = None
        check_date = None
    # ========== END OF NEW SECTION ==========
    
    free_slots = get_free_slots(date_str, settings)
    
    if not free_slots:
        return []
    
    # Find all possible placements within free slots
    candidates = []
    
    for slot in free_slots:
        slot_start = slot["start_min"]
        slot_end = slot["end_min"]
        slot_duration = slot["duration"]
        
        # Can the task fit in this slot?
        if slot_duration < needed_duration:
            continue
        
        # Try multiple positions within this slot
        # Start, middle, and end positions
        positions = [
            slot_start,  # Beginning
            slot_start + (slot_duration - needed_duration) // 2,  # Middle
            slot_end - needed_duration,  # End
        ]
        
        for pos in positions:
            if pos < slot_start or pos + needed_duration > slot_end:
                continue
            
            # Check if this slot ends at least 24 hours before due datetime
            if buffer_datetime and check_date:
                # Convert slot end time to datetime
                slot_end_time = minutes_to_time(pos + needed_duration)
                slot_end_hour = int(slot_end_time.split(":")[0])
                slot_end_minute = int(slot_end_time.split(":")[1])
                slot_end_datetime = dt.datetime.combine(
                    check_date,
                    dt.time(slot_end_hour, slot_end_minute)
                )
                
                # Skip if slot ends less than 24 hours before due
                if slot_end_datetime > buffer_datetime:
                    continue
            # ========== END OF CHECK ==========
            
            # Create candidate slot
            candidate_slot = {
                "start_min": pos,
                "end_min": pos + needed_duration,
                "start_time": minutes_to_time(pos),
                "end_time": minutes_to_time(pos + needed_duration),
                "duration": needed_duration,
            }
            
            # Score this slot
            score = score_time_slot(candidate_slot, task, date_str, settings, mood_log)
            
            # Add explanation
            reason = generate_slot_reason(candidate_slot, task, score, mood_log)
            
            candidates.append({
                "start_time": candidate_slot["start_time"],
                "end_time": candidate_slot["end_time"],
                "score": score,
                "reason": reason,
            })
    
    # Remove duplicate times and sort by score
    seen = set()
    unique_candidates = []
    for c in candidates:
        key = (c["start_time"], c["end_time"])
        if key not in seen:
            seen.add(key)
            unique_candidates.append(c)
    
    unique_candidates.sort(key=lambda x: x["score"], reverse=True)

    def bucket(c: Dict[str, Any]) -> str:
        # bucket by the midpoint hour of the candidate
        s = time_to_minutes(c["start_time"])
        e = time_to_minutes(c["end_time"])
        mid = (s + e) // 2
        if 6*60 <= mid < 12*60:
            return "morning"
        if 12*60 <= mid < 17*60:
            return "afternoon"
        if 17*60 <= mid < 21*60:
            return "evening"
        return "night"

    # Pick best from each bucket (morning/afternoon/evening) if available
    picked: List[Dict[str, Any]] = []
    used_keys = set()

    for b in ["morning", "afternoon", "evening"]:
        for c in unique_candidates:
            if bucket(c) != b:
                continue
            key = (c["start_time"], c["end_time"])
            if key in used_keys:
                continue
            picked.append(c)
            used_keys.add(key)
            break

    # If we still have less than 3, fill with next best overall
    if len(picked) < 3:
        for c in unique_candidates:
            key = (c["start_time"], c["end_time"])
            if key in used_keys:
                continue
            picked.append(c)
            used_keys.add(key)
            if len(picked) == 3:
                break

    return picked
    

def generate_slot_reason(
    slot: Dict[str, Any],
    task: Dict[str, Any],
    score: float,
    mood_log: Optional[Dict[str, Any]]
) -> str:
    """Generate a human-readable reason for why this slot is recommended."""
    reasons = []
    
    slot_mid = (slot["start_min"] + slot["end_min"]) // 2
    hour = slot_mid // 60
    
    # Time of day
    if 6 <= hour < 12:
        reasons.append("morning hours")
    elif 12 <= hour < 17:
        reasons.append("afternoon slot")
    elif 17 <= hour < 21:
        reasons.append("evening time")
    
    # Priority
    priority = task.get("priority", "Medium")
    if priority == "High":
        reasons.append("high priority task")
    
    # Mood
    if mood_log:
        energy = mood_log.get("energy_level", 3)
        if energy >= 4:
            reasons.append("your energy is high")
        elif energy <= 2:
            reasons.append("low energy period")
    
    # Score quality
    if score >= 75:
        return f"Excellent match: {', '.join(reasons[:2])}"
    elif score >= 50:
        return f"Good fit: {', '.join(reasons[:2])}"
    else:
        return f"Available: {', '.join(reasons[:1]) if reasons else 'free time'}"

def suggest_schedule_for_task(task_id: int, due_date_str: str) -> Dict[str, Any]:
    from database import get_task_by_id

    task = get_task_by_id(task_id)
    if not task:
        return {"task_id": task_id, "due_date": due_date_str, "alternatives": [], "has_suggestions": False}

    settings = get_user_settings() or {}
    buffer_hours = int(settings.get("exam_buffer_hours", 24))   # keep 24h buffer

    # Compute latest allowed date = (due datetime - buffer)
    try:
        due_date = dt.date.fromisoformat(task.get("due_date") or due_date_str)
        due_time_str = (task.get("due_time") or "23:59")[:5]
        hh, mm = map(int, due_time_str.split(":"))
        due_dt = dt.datetime.combine(due_date, dt.time(hh, mm))
        latest_allowed_dt = due_dt - dt.timedelta(hours=buffer_hours)
        latest_allowed_date = latest_allowed_dt.date()
    except Exception:
        latest_allowed_date = dt.date.fromisoformat(due_date_str)

    # Search window (how many days back)
    search_days = int(settings.get("schedule_search_days", 7))
    today = dt.date.today()
    start_date = max(today, latest_allowed_date - dt.timedelta(days=search_days - 1))

    all_candidates = []
    cur = latest_allowed_date
    while cur >= start_date:
        cur_str = cur.isoformat()
        mood_log = get_mood_log_by_date(cur_str)
        slots = find_three_best_slots(task, cur_str, settings, mood_log)

        for s in slots:
            all_candidates.append({
                "date": cur_str,
                "start_time": s["start_time"],
                "end_time": s["end_time"],
                "score": s["score"],
                "reason": s["reason"],
            })

        cur -= dt.timedelta(days=1)

    all_candidates.sort(key=lambda x: x["score"], reverse=True)

    return {
        "task_id": task_id,
        "due_date": due_date_str,
        "alternatives": all_candidates[:3],
        "has_suggestions": len(all_candidates) > 0,
    }


def suggest_schedule_for_date(date_str: str) -> Dict[str, Any]:
    """
    Legacy function: suggests schedule for all pending tasks on a date.
    Kept for backward compatibility with weekly schedule display.
    """

    settings = get_user_settings() or {}
    mood_log = get_mood_log_by_date(date_str)

    # Get pending tasks for this date
    all_tasks = get_tasks(status="Pending")
    tasks_for_date = [t for t in all_tasks if t.get("due_date") == date_str]

    if not tasks_for_date:
        return {
            "date": date_str,
            "scheduled_tasks": [],
            "unscheduled_tasks": [],
        }

    scheduled = []
    unscheduled = []

    for task in tasks_for_date:
        # Fix-B scheduler (search earlier dates), but ONLY keep options that fall on this date_str
        res = suggest_schedule_for_task(task["task_id"], task.get("due_date") or date_str)
        alternatives = (res or {}).get("alternatives", [])

        todays_alts = [a for a in alternatives if a.get("date", date_str) == date_str]

        if todays_alts:
            best = todays_alts[0]
            scheduled.append({
                "task_id": task["task_id"],
                "title": task["title"],
                "start_time": best["start_time"],
                "end_time": best["end_time"],
                "duration": task.get("predicted_duration"),
                "priority": task.get("priority"),
            })
        else:
            # Keep the same output type as before (list of task_ids)
            unscheduled.append(task["task_id"])

    return {
        "date": date_str,
        "scheduled_tasks": scheduled,
        "unscheduled_tasks": unscheduled,
    }


"""
scheduler.py - Advanced Auto-Scheduler

Features:
- Finds 3 best time slot alternatives for tasks
- Avoids all fixed blocks and already scheduled tasks
- Considers user preferences (time of day, mood, productive hours)
- Scores slots based on multiple factors
- Supports task splitting for long tasks
"""
