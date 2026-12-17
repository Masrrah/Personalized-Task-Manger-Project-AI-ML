from typing import List, Dict, Any, Optional
import math


def calculate_split_chunks(
    total_duration: int,
    min_chunk: int = 25,
    max_chunk: int = 45,
    threshold: int = 90
) -> List[int]:
    """
    Calculate optimal chunk sizes for splitting a task.
    
    Args:
        total_duration: Total task duration in minutes
        min_chunk: Minimum chunk size (default 25 min)
        max_chunk: Maximum chunk size (default 45 min)
        threshold: Don't split if below this (default 90 min)
    
    Returns:
        List of chunk durations in minutes. Empty list if no split needed.
    
    Examples:
        100 minutes -> [35, 32, 33] (3 chunks)
        120 minutes -> [40, 40, 40] (3 chunks)
        180 minutes -> [45, 45, 45, 45] (4 chunks)
    """
    if total_duration <= threshold:
        return []
    
    # Calculate number of chunks needed
    num_chunks = math.ceil(total_duration / max_chunk)
    
    # Ensure we don't create chunks that are too small
    if total_duration / num_chunks < min_chunk:
        num_chunks = math.floor(total_duration / min_chunk)
    
    if num_chunks <= 1:
        return []
    
    # Calculate base chunk size
    base_chunk = total_duration // num_chunks
    remainder = total_duration % num_chunks
    
    # Distribute duration across chunks
    chunks = []
    for i in range(num_chunks):
        # Add 1 minute to first 'remainder' chunks to distribute evenly
        chunk_size = base_chunk + (1 if i < remainder else 0)
        chunks.append(chunk_size)
    
    return chunks


def should_split_task(task: Dict[str, Any], threshold: int = 90) -> bool:
    """
    Determine if a task should be split.
    
    Args:
        task: Task dictionary with at least 'predicted_duration' key
        threshold: Duration threshold in minutes
    
    Returns:
        True if task should be split, False otherwise
    """
    duration = task.get("predicted_duration", 0)
    
    # Don't split if duration unknown or below threshold
    if not duration or duration <= threshold:
        return False
    
    # Don't split if task is already a sub-task
    if task.get("parent_task_id") is not None:
        return False
    
    # Don't split if task is completed or cancelled
    status = task.get("status", "Pending")
    if status in ["Completed", "Cancelled"]:
        return False
    
    return True


def generate_subtask_titles(
    parent_title: str,
    num_chunks: int,
    category: str = "other"
) -> List[str]:
    """
    Generate meaningful titles for sub-tasks.
    
    Args:
        parent_title: Original task title
        num_chunks: Number of sub-tasks to create
        category: Task category for context
    
    Returns:
        List of sub-task titles
    
    Examples:
        "Study for database exam", 3 -> [
            "Study for database exam - Part 1 (Fundamentals)",
            "Study for database exam - Part 2 (Practice)",
            "Study for database exam - Part 3 (Review)"
        ]
    """
    titles = []
    
    # Category-specific subtask naming
    if category == "study":
        phases = ["Fundamentals", "Practice", "Review", "Deep Dive", "Summary"]
    elif category == "work":
        phases = ["Planning", "Execution", "Review", "Refinement", "Finalization"]
    elif category == "fitness":
        phases = ["Warm-up", "Main Session", "Cool-down", "Stretching", "Recovery"]
    elif category == "personal":
        phases = ["Preparation", "Main Task", "Wrap-up", "Follow-up", "Completion"]
    else:
        phases = ["Part", "Part", "Part", "Part", "Part"]
    
    for i in range(num_chunks):
        if i < len(phases) and phases[i] != "Part":
            titles.append(f"{parent_title} - Part {i+1} ({phases[i]})")
        else:
            titles.append(f"{parent_title} - Part {i+1}")
    
    return titles


def create_subtasks_data(
    parent_task: Dict[str, Any],
    chunks: List[int],
    threshold: int = 90
) -> List[Dict[str, Any]]:
    """
    Create sub-task data structures ready for database insertion.
    
    Args:
        parent_task: Original task dictionary
        chunks: List of duration chunks from calculate_split_chunks()
        threshold: Split threshold (for reference)
    
    Returns:
        List of dictionaries representing sub-tasks
    """
    if not chunks:
        return []
    
    num_chunks = len(chunks)
    parent_title = parent_task.get("title", "Untitled Task")
    category = parent_task.get("category", "other")
    
    # Generate titles
    subtask_titles = generate_subtask_titles(parent_title, num_chunks, category)
    
    # Create sub-task data
    subtasks = []
    for i, (title, duration) in enumerate(zip(subtask_titles, chunks)):
        subtask = {
            "title": title,
            "description": f"Sub-task {i+1} of {num_chunks} from: {parent_title}",
            "category": parent_task.get("category"),
            "difficulty": max(1, parent_task.get("difficulty", 3) - 1),  # Slightly easier
            "importance": parent_task.get("importance"),
            "due_date": parent_task.get("due_date"),
            "due_time": parent_task.get("due_time", "23:59"),
            "predicted_duration": duration,
            "priority": parent_task.get("priority"),
            "time_of_day_preference": parent_task.get("time_of_day_preference", "any"),
            "notes": f"Auto-generated sub-task from '{parent_title}' (Part {i+1}/{num_chunks})",
            "parent_task_id": parent_task.get("task_id"),
            "subtask_order": i + 1,
        }
        subtasks.append(subtask)
    
    return subtasks


def split_task(
    task: Dict[str, Any],
    min_chunk: int = 25,
    max_chunk: int = 45,
    threshold: int = 90
) -> Dict[str, Any]:
    """
    Main function to split a task into sub-tasks.
    
    Args:
        task: Task dictionary to split
        min_chunk: Minimum chunk size in minutes
        max_chunk: Maximum chunk size in minutes
        threshold: Split threshold in minutes
    
    Returns:
        Dictionary with:
        {
            "should_split": bool,
            "num_chunks": int,
            "chunks": List[int],
            "subtasks": List[Dict],
            "original_duration": int,
            "total_subtask_duration": int
        }
    """
    result = {
        "should_split": False,
        "num_chunks": 0,
        "chunks": [],
        "subtasks": [],
        "original_duration": task.get("predicted_duration", 0),
        "total_subtask_duration": 0
    }
    
    # Check if splitting is needed
    if not should_split_task(task, threshold):
        return result
    
    # Calculate chunks
    duration = task.get("predicted_duration", 0)
    chunks = calculate_split_chunks(duration, min_chunk, max_chunk, threshold)
    
    if not chunks:
        return result
    
    # Create sub-tasks
    subtasks = create_subtasks_data(task, chunks, threshold)
    
    result.update({
        "should_split": True,
        "num_chunks": len(chunks),
        "chunks": chunks,
        "subtasks": subtasks,
        "total_subtask_duration": sum(chunks)
    })
    
    return result


def get_subtask_summary(split_result: Dict[str, Any]) -> str:
    """
    Generate a human-readable summary of the split.
    
    Args:
        split_result: Result from split_task()
    
    Returns:
        Summary string
    """
    if not split_result["should_split"]:
        return "Task does not need splitting."
    
    num_chunks = split_result["num_chunks"]
    chunks = split_result["chunks"]
    original = split_result["original_duration"]
    
    chunk_str = ", ".join(f"{c} min" for c in chunks)
    
    return (
        f"Split into {num_chunks} sub-tasks:\n"
        f"Original duration: {original} minutes\n"
        f"Sub-task durations: {chunk_str}\n"
        f"Total: {sum(chunks)} minutes"
    )


# EXAMPLES & TESTING

if __name__ == "__main__":
    # Example 1: Task that needs splitting
    task1 = {
        "task_id": 1,
        "title": "Study for database exam",
        "description": "Cover all chapters",
        "category": "study",
        "difficulty": 4,
        "importance": 5,
        "due_date": "2025-01-20",
        "predicted_duration": 120,
        "priority": "High",
        "time_of_day_preference": "afternoon",
        "status": "Pending"
    }
    
    result1 = split_task(task1)
    print("="*60)
    print("Example 1: 120-minute study task")
    print("="*60)
    print(get_subtask_summary(result1))
    print("\nSub-tasks:")
    for i, st in enumerate(result1["subtasks"], 1):
        print(f"{i}. {st['title']} - {st['predicted_duration']} min")
    
    # Example 2: Task below threshold
    task2 = {
        "task_id": 2,
        "title": "Quick grocery shopping",
        "category": "personal",
        "predicted_duration": 45,
        "status": "Pending"
    }
    
    result2 = split_task(task2)
    print("\n" + "="*60)
    print("Example 2: 45-minute task (below threshold)")
    print("="*60)
    print(get_subtask_summary(result2))
    
    # Example 3: Long work task
    task3 = {
        "task_id": 3,
        "title": "Complete project report",
        "category": "work",
        "difficulty": 5,
        "importance": 5,
        "due_date": "2025-01-25",
        "predicted_duration": 180,
        "priority": "High",
        "status": "Pending"
    }
    
    result3 = split_task(task3)
    print("\n" + "="*60)
    print("Example 3: 180-minute work task")
    print("="*60)
    print(get_subtask_summary(result3))
    print("\nSub-tasks:")
    for i, st in enumerate(result3["subtasks"], 1):
        print(f"{i}. {st['title']} - {st['predicted_duration']} min")