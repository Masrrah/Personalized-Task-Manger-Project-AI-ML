import datetime
import streamlit as st
from database import (
    init_db,
    add_fixed_block,
    get_all_fixed_blocks,
    delete_fixed_block,
    get_user_settings,
    update_user_settings
)
from utils import load_vintage_css, create_vintage_header


# ✅ MUST be first Streamlit call
st.set_page_config(
    page_title="Schedule Settings",
    page_icon="⚙️",
    layout="wide"
)

# ✅ Load global vintage CSS + header
load_vintage_css()
create_vintage_header(
    "Schedule Settings",
    "Configure availability, sleep hours, fixed commitments, and productivity preferences."
)

# Initialize database
init_db()

st.set_page_config(
    page_title="Schedule Settings",
    page_icon="⚙️",
    layout="wide"
)

# Helper functions
def calculate_time_duration(start_time, end_time):
    """Calculate duration in hours, handling overnight periods."""
    start_minutes = start_time.hour * 60 + start_time.minute
    end_minutes = end_time.hour * 60 + end_time.minute
    
    if end_minutes <= start_minutes:
        # Overnight
        duration_minutes = (24 * 60 - start_minutes) + end_minutes
    else:
        duration_minutes = end_minutes - start_minutes
    
    return duration_minutes / 60

def validate_time_range(start_time, end_time, range_name):
    """Validate time range and return (is_valid, message)."""
    if start_time == end_time:
        return False, f"⚠️ {range_name} start and end times cannot be the same!"
    
    duration = calculate_time_duration(start_time, end_time)
    
    if range_name == "Sleep" and duration > 16:
        return False, f"⚠️ {range_name} duration ({duration:.1f} hours) is too long!"
    
    if duration <= 0:
        return False, f"⚠️ Invalid {range_name} duration!"
    
    return True, f"✅ {range_name} duration: {duration:.1f} hours"

# Page header
st.title("⚙️ Schedule Settings")
st.write("Configure your **task availability**, **fixed commitments**, and **productivity preferences** all in one place!")

st.markdown("---")

# Tabs for organization
tab1, tab2, tab3 = st.tabs([
    "⏰ Task Availability & Sleep", 
    "📅 Fixed Commitments",
    "🎯 Productivity Settings"
])

# Load current settings
settings = get_user_settings() or {}

# TAB 1: TASK AVAILABILITY & SLEEP HOURS
with tab1:
    # TASK AVAILABILITY SECTION
    st.markdown('<div class="vintage-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-header">⏰ Task Availability Window</div>', unsafe_allow_html=True)
    st.markdown("<div class='help-text'>🎯 Set when you're available for scheduling tasks (free time, study time, personal hours, etc.)</div>", unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    with col1:
        current_task_start = datetime.datetime.strptime(
            settings.get('work_start_time', '09:00'), '%H:%M'
        ).time()
        
        task_start = st.time_input(
            "Available From",
            value=current_task_start,
            help="When can you start doing tasks?",
            key="task_start"
        )
    
    with col2:
        current_task_end = datetime.datetime.strptime(
            settings.get('work_end_time', '17:00'), '%H:%M'
        ).time()
        
        task_end = st.time_input(
            "Available Until",
            value=current_task_end,
            help="When do you stop doing tasks?",
            key="task_end"
        )
    
    # Validate task availability
    is_valid_task, task_msg = validate_time_range(task_start, task_end, "Task availability")
    if is_valid_task:
        st.success(f"{task_msg} ({task_start.strftime('%H:%M')} - {task_end.strftime('%H:%M')})")
    else:
        st.error(task_msg)
    
    # Add helpful examples
    with st.expander("💡 Examples for different lifestyles"):
        st.markdown("""
        **Student Schedule:**
        - Available: 14:00-23:00 (after classes until bedtime)
        
        **9-5 Worker:**
        - Available: 18:00-22:00 (evenings after work)
        
        **Flexible/Remote:**
        - Available: 09:00-17:00 (traditional work hours)
        
        **Split Schedule:**
        - Available: 08:00-12:00, 18:00-22:00
        """)
        st.caption("Note: For split schedules, add the first block as a Fixed Commitment, then set availability for the second block.")
    
    if st.button("💾 Save Availability", key="save_availability", use_container_width=True):
        if is_valid_task:
            success = update_user_settings(
                work_start_time=task_start.strftime('%H:%M'),
                work_end_time=task_end.strftime('%H:%M')
            )
            if success:
                st.success("✅ Availability window updated!")
                st.rerun()
            else:
                st.error("❌ Failed to update settings")
        else:
            st.warning("Please fix the time range before saving.")
    
    st.markdown('</div>', unsafe_allow_html=True)
    
    # SLEEP HOURS SECTION
    st.markdown('<div class="vintage-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-header">😴 Sleep Schedule</div>', unsafe_allow_html=True)
    
    st.markdown('<div class="help-text">💤 These hours will be automatically blocked in your schedule</div>', unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        current_sleep_start = datetime.datetime.strptime(
            settings.get('sleep_start_time', '23:00'), '%H:%M'
        ).time()
        
        sleep_start = st.time_input(
            "Sleep Start",
            value=current_sleep_start,
            help="When do you typically go to bed?",
            key="sleep_start"
        )
    
    with col2:
        current_sleep_end = datetime.datetime.strptime(
            settings.get('sleep_end_time', '07:00'), '%H:%M'
        ).time()
        
        sleep_end = st.time_input(
            "Sleep End",
            value=current_sleep_end,
            help="When do you typically wake up?",
            key="sleep_end"
        )
    
    # Validate sleep schedule
    is_valid_sleep, sleep_msg = validate_time_range(sleep_start, sleep_end, "Sleep")
    if is_valid_sleep:
        sleep_hours = calculate_time_duration(sleep_start, sleep_end)
        if sleep_hours < 6:
            st.warning(f"{sleep_msg} - Consider getting more rest!")
        elif sleep_hours > 10:
            st.info(f"{sleep_msg}")
        else:
            st.success(f"{sleep_msg} - Healthy range!")
    else:
        st.error(sleep_msg)
    
    # Check if sleep overlaps with task availability
    if is_valid_task and is_valid_sleep:
        # Simple overlap check (could be improved)
        task_start_min = task_start.hour * 60 + task_start.minute
        task_end_min = task_end.hour * 60 + task_end.minute
        sleep_start_min = sleep_start.hour * 60 + sleep_start.minute
        sleep_end_min = sleep_end.hour * 60 + sleep_end.minute
        
        # Handle overnight sleep
        if sleep_end_min <= sleep_start_min:
            sleep_end_min += 24 * 60
        
        # Handle overnight task availability (unlikely but possible)
        if task_end_min <= task_start_min:
            task_end_min += 24 * 60
        
        # Check for overlap
        if not (task_end_min <= sleep_start_min or task_start_min >= sleep_end_min):
            st.warning("⚠️ Warning: Sleep hours overlap with your task availability window!")
    
    if st.button("💾 Save Sleep Schedule", key="save_sleep", use_container_width=True):
        if is_valid_sleep:
            success = update_user_settings(
                sleep_start_time=sleep_start.strftime('%H:%M'),
                sleep_end_time=sleep_end.strftime('%H:%M')
            )
            if success:
                st.success("✅ Sleep schedule updated!")
                st.rerun()
            else:
                st.error("❌ Failed to update settings")
        else:
            st.warning("Please fix the sleep schedule before saving.")
    
    st.markdown('</div>', unsafe_allow_html=True)

# TAB 2: FIXED COMMITMENTS
with tab2:
    st.markdown('<div class="vintage-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-header">➕ Add Fixed Commitment</div>', unsafe_allow_html=True)
    
    st.markdown('<div class="help-text">📌 Add recurring events (classes, work) or one-time appointments</div>', unsafe_allow_html=True)
    
    # Constants
    DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    DAY_TO_INT = {name: idx for idx, name in enumerate(DAY_NAMES)}
    BLOCK_TYPES = ["class", "work", "appointment", "exercise", "meal", "social", "other"]
    
    with st.form("fixed_block_form", clear_on_submit=True):
        block_type = st.selectbox(
            "Type",
            BLOCK_TYPES,
            index=0,
            help="What kind of commitment is this?"
        )
        
        title = st.text_input(
            "Title", 
            placeholder="e.g., Database Class, Gym Session, Doctor Appointment",
            help="Give this commitment a descriptive name"
        )
        
        recurring = st.checkbox(
            "Recurring weekly?", 
            value=True,
            help="Check if this repeats every week"
        )
        
        col_date1, col_date2 = st.columns(2)
        
        day_of_week_list = []
        specific_date = None
        
        if recurring:
            days_selected = col_date1.multiselect(
                "Days of week",
                options=DAY_NAMES,
                default=["Monday"],
                help="Select days this commitment repeats"
            )
            day_of_week_list = [DAY_TO_INT[d] for d in days_selected]
        else:
            selected_date = col_date1.date_input(
                "Specific date", 
                value=datetime.date.today(),
                help="When is this one-time event?"
            )
            specific_date = selected_date.isoformat()
        
        col_time1, col_time2 = st.columns(2)
        start_time = col_time1.time_input("Start time", value=datetime.time(9, 0))
        end_time = col_time2.time_input("End time", value=datetime.time(10, 0))
        
        description = st.text_area(
            "Description (optional)", 
            height=60,
            placeholder="Add details...",
            max_chars=200
        )
        
        submitted = st.form_submit_button("💾 Save Commitment", use_container_width=True)
    
    if submitted:
        # Validation
        errors = []
        
        if not title or title.strip() == "":
            errors.append("Please provide a title")
        
        if recurring and not day_of_week_list:
            errors.append("Select at least one day of the week for recurring events")
        
        if end_time <= start_time:
            duration_hours = calculate_time_duration(start_time, end_time)
            if duration_hours > 6:  # Arbitrary limit for single block
                errors.append(f"Commitment duration ({duration_hours:.1f} hours) is too long. Consider splitting into multiple blocks.")
        
        if errors:
            for error in errors:
                st.error(f"❌ {error}")
        else:
            # Save logic
            start_str = start_time.strftime("%H:%M")
            end_str = end_time.strftime("%H:%M")
            is_overnight = end_time <= start_time
            
            try:
                blocks_added = 0
                final_title = title.strip()
                
                if recurring:
                    for dow in day_of_week_list:
                        if not is_overnight:
                            add_fixed_block(
                                block_type=block_type,
                                title=final_title,
                                day_of_week=dow,
                                specific_date=None,
                                start_time=start_str,
                                end_time=end_str,
                                recurring=True,
                                description=description.strip() if description else ""
                            )
                            blocks_added += 1
                        else:
                            # Overnight: split into two parts
                            add_fixed_block(
                                block_type=block_type,
                                title=f"{final_title} (Part 1)",
                                day_of_week=dow,
                                specific_date=None,
                                start_time=start_str,
                                end_time="23:59",
                                recurring=True,
                                description=description.strip() if description else ""
                            )
                            
                            next_dow = (dow + 1) % 7
                            add_fixed_block(
                                block_type=block_type,
                                title=f"{final_title} (Part 2)",
                                day_of_week=next_dow,
                                specific_date=None,
                                start_time="00:00",
                                end_time=end_str,
                                recurring=True,
                                description=description.strip() if description else ""
                            )
                            blocks_added += 2
                    
                    st.success(f"✅ Added {blocks_added} recurring block(s)!")
                
                else:
                    if not is_overnight:
                        add_fixed_block(
                            block_type=block_type,
                            title=final_title,
                            day_of_week=None,
                            specific_date=specific_date,
                            start_time=start_str,
                            end_time=end_str,
                            recurring=False,
                            description=description.strip() if description else ""
                        )
                        blocks_added = 1
                    else:
                        d = datetime.date.fromisoformat(specific_date)
                        next_d = d + datetime.timedelta(days=1)
                        
                        add_fixed_block(
                            block_type=block_type,
                            title=f"{final_title} (Part 1)",
                            day_of_week=None,
                            specific_date=specific_date,
                            start_time=start_str,
                            end_time="23:59",
                            recurring=False,
                            description=description.strip() if description else ""
                        )
                        
                        add_fixed_block(
                            block_type=block_type,
                            title=f"{final_title} (Part 2)",
                            day_of_week=None,
                            specific_date=next_d.isoformat(),
                            start_time="00:00",
                            end_time=end_str,
                            recurring=False,
                            description=description.strip() if description else ""
                        )
                        blocks_added = 2
                    
                    st.success(f"✅ Added one-time commitment!")
                
                st.rerun()
                
            except Exception as e:
                st.error(f"❌ Error saving commitment: {str(e)}")
    
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Display existing blocks
    st.markdown("---")
    st.subheader("📋 Your Fixed Commitments")
    
    blocks = get_all_fixed_blocks()
    
    if not blocks:
        st.info("ℹ️ No commitments yet. Add one using the form above.")
    else:
        # Group by category
        grouped = {}
        
        for row in blocks:
            if row["recurring"]:
                dow = row["day_of_week"]
                if dow is not None and 0 <= dow < 7:
                    day_label = DAY_NAMES[dow]
                else:
                    day_label = "Unknown"
                key = f"Weekly — {day_label}"
            else:
                key = f"Date — {row['specific_date']}"
            
            grouped.setdefault(key, []).append(row)
        
        # Sort groups
        def sort_key(group_label):
            if group_label.startswith("Weekly"):
                day_name = group_label.split("—")[1].strip()
                try:
                    return (0, DAY_TO_INT[day_name])
                except:
                    return (0, 999)
            else:
                date_str = group_label.split("—")[1].strip()
                try:
                    return (1, datetime.date.fromisoformat(date_str))
                except:
                    return (1, datetime.date.max)
        
        sorted_groups = sorted(grouped.keys(), key=sort_key)
        
        for group_label in sorted_groups:
            group = grouped[group_label]
            
            with st.expander(f"**{group_label}** — {len(group)} commitment(s)", expanded=False):
                for row in group:
                    block_id = row["block_id"]
                    
                    st.markdown(
                        f'<div class="block-item">'
                        f'<strong>📌 {row["title"]}</strong><br>'
                        f'<small>Type: {row["block_type"].title()} | '
                        f'Time: {row["start_time"]} → {row["end_time"]}</small>',
                        unsafe_allow_html=True
                    )
                    
                    if row["description"]:
                        st.caption(f"📝 {row['description']}")
                    
                    if st.button("🗑️ Delete", key=f"delete_{block_id}", use_container_width=True):
                        delete_fixed_block(block_id)
                        st.success("✅ Deleted!")
                        st.rerun()
                    
                    st.markdown('</div>', unsafe_allow_html=True)
        
        # Summary
        st.markdown("---")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Total Commitments", len(blocks))
        with col2:
            recurring = sum(1 for b in blocks if b["recurring"])
            st.metric("Recurring", recurring)
        with col3:
            onetime = sum(1 for b in blocks if not b["recurring"])
            st.metric("One-time", onetime)
            

# TAB 3: PRODUCTIVITY SETTINGS
with tab3:
    st.markdown('<div class="vintage-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-header">⚡ Peak Productivity Hours</div>', unsafe_allow_html=True)
    
    st.markdown('<div class="help-text">🎯 Important tasks will be prioritized during these hours</div>', unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        current_prod_start = datetime.datetime.strptime(
            settings.get('productive_hours_start', '14:00'), '%H:%M'
        ).time()
        
        prod_start = st.time_input(
            "Peak Start",
            value=current_prod_start,
            help="When are you most focused?",
            key="prod_start"
        )
    
    with col2:
        current_prod_end = datetime.datetime.strptime(
            settings.get('productive_hours_end', '17:00'), '%H:%M'
        ).time()
        
        prod_end = st.time_input(
            "Peak End",
            value=current_prod_end,
            help="When does peak productivity end?",
            key="prod_end"
        )
    
    # Validate peak hours
    is_valid_peak, peak_msg = validate_time_range(prod_start, prod_end, "Peak productivity")
    if is_valid_peak:
        peak_hours = calculate_time_duration(prod_start, prod_end)
        if peak_hours > 6:
            st.warning(f"{peak_msg} - Long peak period. Consider a shorter, more focused window.")
        else:
            st.success(peak_msg)
    else:
        st.error(peak_msg)
    
    st.markdown("---")
    
    # Task management settings
    st.markdown('<div class="section-header">🎛️ Task Management</div>', unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        current_break = settings.get('min_break_between_tasks', 10)
        min_break = st.slider(
            "Break Between Tasks (minutes)",
            min_value=0,
            max_value=30,
            value=current_break,
            step=5,
            help="Buffer time between consecutive tasks"
        )
    
    with col2:
        current_threshold = settings.get('task_split_threshold', 90)
        split_threshold = st.slider(
            "Task Split Threshold (minutes)",
            min_value=30,
            max_value=180,
            value=current_threshold,
            step=15,
            help="Tasks longer than this will be suggested for splitting"
        )
    
    # Mood-based scheduling
    current_mood_enabled = settings.get('enable_mood_based_scheduling', 1)
    mood_scheduling = st.checkbox(
        "Enable Mood-Based Scheduling",
        value=bool(current_mood_enabled),
        help="Adjust task suggestions based on your logged mood and energy levels"
    )
    
    if mood_scheduling:
        st.success("✅ AI will adapt scheduling to your mood & energy levels")
    else:
        st.info("ℹ️ Task scheduling will follow standard prioritization")
    
    if st.button("💾 Save Productivity Settings", key="save_prod", use_container_width=True):
        if is_valid_peak:
            success = update_user_settings(
                productive_hours_start=prod_start.strftime('%H:%M'),
                productive_hours_end=prod_end.strftime('%H:%M'),
                min_break_between_tasks=min_break,
                task_split_threshold=split_threshold,
                enable_mood_based_scheduling=1 if mood_scheduling else 0
            )
            if success:
                st.success("✅ Productivity settings saved!")
                st.rerun()
            else:
                st.error("❌ Failed to save settings")
        else:
            st.warning("Please fix the peak productivity hours before saving.")
    
    st.markdown('</div>', unsafe_allow_html=True)

# Footer
st.markdown("---")
st.info("""
💡 **Pro Tips:**
1. **Availability Window**: Set when YOU can actually do tasks, not when others expect you to
2. **Sleep Consistency**: Regular sleep schedule improves task completion rates
3. **Peak Hours**: Keep peak productivity window to 2-4 hours for maximum focus
4. **Fixed Commitments**: Add ALL regular commitments (classes, work, meals) first
5. **Breaks**: Short breaks between tasks prevent burnout and maintain focus
6. **Task Splitting**: Break long tasks (>90 min) into smaller chunks for better completion

**Remember**: Your schedule should work FOR you, not against you!
""")
