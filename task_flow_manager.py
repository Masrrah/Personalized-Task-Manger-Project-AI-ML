import datetime
from typing import List, Dict, Any, Optional
from database import (
    get_tasks, 
    update_task_status, 
    get_user_settings,
    get_recent_mood_logs
)


# CONFIGURATION
class TaskFlowConfig:
    """Configuration for task flow management"""
    
    # Auto-archive thresholds
    AUTO_ARCHIVE_COMPLETED_DAYS = 7  
    AUTO_ARCHIVE_CANCELLED_DAYS = 3  
    
    # Workload limits
    MAX_ACTIVE_TASKS = 15  
    MAX_PENDING_TASKS = 10  
    MAX_OVERDUE_TASKS = 5   
    
    # Priority thresholds
    CRITICAL_DEADLINE_HOURS = 24 
    URGENT_DEADLINE_DAYS = 3      # Tasks due within 3 days are urgent
    
    # Workload scoring
    HEAVY_WORKLOAD_SCORE = 100  # Total minutes above which workload is "heavy"
    
    # Display limits
    MAX_TASKS_PER_COLUMN = 20  # Maximum tasks to show per status column


def calculate_task_urgency_score(task: Dict[str, Any]) -> float:
    """
    Calculate urgency score (0-100) based on multiple factors.
    Higher score = more urgent.
    """
    score = 0.0
    today = datetime.date.today()
    
    # Factor 1: Days until due (0-40 points)
    due_date_str = task.get("due_date")
    if due_date_str:
        try:
            due_date = datetime.date.fromisoformat(due_date_str)
            days_until = (due_date - today).days
            
            if days_until < 0:
                # Overdue - maximum urgency
                score += 40
            elif days_until == 0:
                # Due today
                score += 35
            elif days_until <= 1:
                # Due tomorrow
                score += 30
            elif days_until <= 3:
                # Due within 3 days
                score += 20
            elif days_until <= 7:
                # Due within a week
                score += 10
            else:
                # More than a week away
                score += max(0, 10 - days_until / 7)
        except Exception:
            pass
    
    # Factor 2: Priority (0-30 points)
    priority = task.get("priority", "Medium")
    priority_scores = {"High": 30, "Medium": 15, "Low": 5}
    score += priority_scores.get(priority, 10)
    
    # Factor 3: Importance (0-15 points)
    importance = task.get("importance", 3)
    score += (importance / 5) * 15
    
    # Factor 4: Not yet scheduled (0-15 points)
    if not task.get("scheduled_start_time"):
        score += 15
    
    return min(score, 100)


def calculate_workload_metrics(tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Calculate current workload metrics.
    """
    today = datetime.date.today()
    
    metrics = {
        "total_active": 0,
        "pending_count": 0,
        "in_progress_count": 0,
        "overdue_count": 0,
        "due_today_count": 0,
        "due_this_week_count": 0,
        "scheduled_count": 0,
        "unscheduled_count": 0,
        "total_pending_minutes": 0,
        "workload_level": "light",  # light, moderate, heavy, overloaded
    }
    
    for task in tasks:
        status = task.get("status", "Pending")
        
        if status == "Pending":
            metrics["pending_count"] += 1
            metrics["total_active"] += 1
            metrics["total_pending_minutes"] += task.get("predicted_duration", 0)
            
            if not task.get("scheduled_start_time"):
                metrics["unscheduled_count"] += 1
            else:
                metrics["scheduled_count"] += 1
        
        elif status == "In Progress":
            metrics["in_progress_count"] += 1
            metrics["total_active"] += 1
        
        # Check due dates
        due_date_str = task.get("due_date")
        if due_date_str and status in ["Pending", "In Progress"]:
            try:
                due_date = datetime.date.fromisoformat(due_date_str)
                days_until = (due_date - today).days
                
                if days_until < 0:
                    metrics["overdue_count"] += 1
                elif days_until == 0:
                    metrics["due_today_count"] += 1
                elif days_until <= 7:
                    metrics["due_this_week_count"] += 1
            except Exception:
                pass
    
    # Determine workload level
    total_minutes = metrics["total_pending_minutes"]
    active_count = metrics["total_active"]
    
    if active_count > TaskFlowConfig.MAX_ACTIVE_TASKS or total_minutes > TaskFlowConfig.HEAVY_WORKLOAD_SCORE * 1.5:
        metrics["workload_level"] = "overloaded"
    elif total_minutes > TaskFlowConfig.HEAVY_WORKLOAD_SCORE:
        metrics["workload_level"] = "heavy"
    elif active_count > TaskFlowConfig.MAX_ACTIVE_TASKS * 0.7:
        metrics["workload_level"] = "moderate"
    else:
        metrics["workload_level"] = "light"
    
    return metrics


def should_auto_archive(task: Dict[str, Any]) -> bool:
    """
    Determine if a task should be automatically archived.
    """
    status = task.get("status")
    completed_at = task.get("completed_at")
    
    if not status or not completed_at:
        return False
    
    try:
        completed_date = datetime.datetime.fromisoformat(completed_at).date()
        days_since = (datetime.date.today() - completed_date).days
        
        if status == "Completed" and days_since > TaskFlowConfig.AUTO_ARCHIVE_COMPLETED_DAYS:
            return True
        
        if status == "Cancelled" and days_since > TaskFlowConfig.AUTO_ARCHIVE_CANCELLED_DAYS:
            return True
    
    except Exception:
        pass
    
    return False


def prioritize_tasks(tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Sort tasks by urgency score (descending).
    """
    for task in tasks:
        task["_urgency_score"] = calculate_task_urgency_score(task)
    
    return sorted(tasks, key=lambda t: t.get("_urgency_score", 0), reverse=True)


def get_smart_task_recommendations(tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Generate intelligent recommendations based on current task state.
    """
    metrics = calculate_workload_metrics(tasks)
    recommendations = []
    
    # Check for overdue tasks
    if metrics["overdue_count"] > 0:
        recommendations.append({
            "type": "critical",
            "icon": "🚨",
            "title": f"{metrics['overdue_count']} Overdue Task(s)",
            "message": "Focus on overdue tasks immediately or reschedule them.",
            "action": "filter_overdue"
        })
    
    # Check for workload
    if metrics["workload_level"] == "overloaded":
        recommendations.append({
            "type": "warning",
            "icon": "⚠️",
            "title": "Workload Overload",
            "message": f"{metrics['total_active']} active tasks. Consider postponing low-priority tasks.",
            "action": "reduce_workload"
        })
    
    # Check for unscheduled tasks
    if metrics["unscheduled_count"] > 5:
        recommendations.append({
            "type": "info",
            "icon": "📅",
            "title": f"{metrics['unscheduled_count']} Unscheduled Tasks",
            "message": "Schedule your pending tasks for better time management.",
            "action": "schedule_pending"
        })
    
    # Check for tasks due today
    if metrics["due_today_count"] > 0:
        recommendations.append({
            "type": "urgent",
            "icon": "⏰",
            "title": f"{metrics['due_today_count']} Task(s) Due Today",
            "message": "Prioritize these tasks in your schedule.",
            "action": "focus_today"
        })
    
    # Positive feedback for light workload
    if metrics["workload_level"] == "light" and metrics["total_active"] > 0:
        recommendations.append({
            "type": "success",
            "icon": "✅",
            "title": "Manageable Workload",
            "message": "You're in good shape. Keep up the momentum!",
            "action": None
        })
    
    return {
        "metrics": metrics,
        "recommendations": recommendations
    }


def filter_tasks_for_display(
    tasks: List[Dict[str, Any]], 
    status: str,
    limit: Optional[int] = None
) -> List[Dict[str, Any]]:

    filtered = [t for t in tasks if t.get("status") == status]
    
    if status in ["Pending", "In Progress"]:
        # Sort by urgency for active tasks
        filtered = prioritize_tasks(filtered)
    else:
        # Sort by completion date for completed/cancelled (safe against None)
        def _safe_date_key(t):
            return (
                t.get("completed_at")
                or t.get("updated_at")
                or t.get("created_at")
                or ""
            )

        filtered = sorted(
            filtered,
            key=_safe_date_key,
            reverse=True
        )



# INTEGRATION FUNCTIONS
def get_dashboard_data() -> Dict[str, Any]:
    """
    Get all data needed for smart dashboard display.
    This is the main function to call from your Streamlit app.
    """
    all_tasks = get_tasks()
    
    # Calculate metrics and recommendations
    insights = get_smart_task_recommendations(all_tasks)
    
    # Filter tasks for each column (with limits)
    display_tasks = {
        "Pending": filter_tasks_for_display(all_tasks, "Pending"),
        "In Progress": filter_tasks_for_display(all_tasks, "In Progress"),
        "Completed": filter_tasks_for_display(all_tasks, "Completed", limit=10),
        "Cancelled": filter_tasks_for_display(all_tasks, "Cancelled", limit=5),
    }
    
    # Identify archivable tasks
    archivable = [t for t in all_tasks if should_auto_archive(t)]
    
    return {
        "tasks": display_tasks,
        "metrics": insights["metrics"],
        "recommendations": insights["recommendations"],
        "archivable_count": len(archivable),
        "archivable_tasks": archivable,
    }


def auto_archive_old_tasks() -> Dict[str, int]:
    """
    Automatically archive old completed/cancelled tasks.
    Returns count of archived tasks by status.
    
    NOTE: This creates a new "Archived" status. You'll need to update
    your database schema if you want to use this feature.
    
    Alternative: Just delete old completed tasks instead.
    """
    all_tasks = get_tasks()
    archived = {"Completed": 0, "Cancelled": 0}
    
    for task in all_tasks:
        if should_auto_archive(task):
            # Option 1: Update to "Archived" status (requires schema update)
            # update_task_status(task["task_id"], "Archived")
            
            # Option 2: Just mark with a flag (no schema change needed)
            # This is a placeholder - you'd need to add an "archived" column
            
            archived[task["status"]] += 1
    
    return archived


# TESTING
if __name__ == "__main__":
    print("="*60)
    print("TASK FLOW MANAGEMENT ALGORITHM - TEST")
    print("="*60)
    
    # Mock tasks for testing
    mock_tasks = [
        {
            "task_id": 1,
            "title": "Overdue assignment",
            "status": "Pending",
            "priority": "High",
            "importance": 5,
            "due_date": (datetime.date.today() - datetime.timedelta(days=2)).isoformat(),
            "predicted_duration": 120,
            "scheduled_start_time": None,
        },
        {
            "task_id": 2,
            "title": "Due today",
            "status": "Pending",
            "priority": "High",
            "importance": 4,
            "due_date": datetime.date.today().isoformat(),
            "predicted_duration": 60,
            "scheduled_start_time": "14:00",
        },
        {
            "task_id": 3,
            "title": "Low priority task",
            "status": "Pending",
            "priority": "Low",
            "importance": 2,
            "due_date": (datetime.date.today() + datetime.timedelta(days=7)).isoformat(),
            "predicted_duration": 30,
            "scheduled_start_time": None,
        },
    ]
    
    # Test urgency scoring
    print("\n" + "="*60)
    print("URGENCY SCORING TEST")
    print("="*60)
    for task in mock_tasks:
        score = calculate_task_urgency_score(task)
        print(f"{task['title']}: {score:.1f}/100")
    
    # Test workload metrics
    print("\n" + "="*60)
    print("WORKLOAD METRICS TEST")
    print("="*60)
    metrics = calculate_workload_metrics(mock_tasks)
    for key, value in metrics.items():
        print(f"{key}: {value}")
    
    # Test recommendations
    print("\n" + "="*60)
    print("RECOMMENDATIONS TEST")
    print("="*60)
    insights = get_smart_task_recommendations(mock_tasks)
    for rec in insights["recommendations"]:
        print(f"{rec['icon']} {rec['title']}")
        print(f"   {rec['message']}")
    
    print("\n✅ Tests completed!")