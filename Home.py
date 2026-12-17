import datetime
import calendar
from typing import Dict

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.io as pio
pio.templates.default = "plotly_white"

from ml_predict import predict_task
from scheduler import suggest_schedule_for_task
from task_splitting import split_task, get_subtask_summary

from task_flow_manager import (
    get_dashboard_data,
    get_smart_task_recommendations,
    TaskFlowConfig,
    calculate_task_urgency_score,
)

try:
    from utils import load_vintage_css, create_vintage_header
except Exception:
    def load_vintage_css():
        st.markdown(
            """
            <style>
              /* Minimal safe fallback (light, readable) */
              .vintage-divider{height:1px;background:rgba(0,0,0,.08);margin:1.25rem 0;}
              .fallback-header{
                background:#fffcf5;border:1px solid #e8e1d4;border-radius:16px;
                padding:1.4rem 1.6rem;margin:.5rem 0 1.2rem 0;
              }
              .fallback-title{font-size:1.8rem;font-weight:700;color:#3d352b;margin:0;}
              .fallback-sub{color:#8b7d6b;margin:.25rem 0 0 0;}
            </style>
            """,
            unsafe_allow_html=True,
        )

    def create_vintage_header(title: str, subtitle: str = ""):
        st.markdown(
            f"""
            <div class="fallback-header">
              <div class="fallback-title">{title}</div>
              <div class="fallback-sub">{subtitle}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

from database import (
    init_db,
    add_task,
    get_tasks,
    get_task_by_id,
    update_task_status,
    delete_task,
    schedule_task,
    unschedule_task,
    get_recent_mood_logs,
    get_task_statistics,
    get_mood_statistics,

    # Task splitting + analytics
    add_subtask,
    mark_task_as_split,
    get_task_with_subtasks,
    update_parent_progress,
    update_actual_duration,
    calculate_mae,
)

def apply_light_plotly(fig):
    text_color = "#3d352b"

    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=text_color, size=13),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            bordercolor="rgba(0,0,0,0)",
            font=dict(color=text_color),
        ),
        margin=dict(l=30, r=30, t=50, b=30),
    )

    # Axes labels + ticks (THIS is what makes text visible)
    fig.update_xaxes(
        tickfont=dict(color=text_color),
        title_font=dict(color=text_color),
        gridcolor="rgba(61,53,43,0.15)",
        zerolinecolor="rgba(61,53,43,0.2)",
    )
    fig.update_yaxes(
        tickfont=dict(color=text_color),
        title_font=dict(color=text_color),
        gridcolor="rgba(61,53,43,0.15)",
        zerolinecolor="rgba(61,53,43,0.2)",
    )

    return fig


# App init
init_db()

st.set_page_config(
    page_title="Task Manager Dashboard",
    page_icon="📋",
    layout="wide",
)

# Load theme
load_vintage_css()
create_vintage_header("Task Management Dashboard", "Your personalized productivity companion")
st.markdown(
"""
<style>

:root {
  --bg-main: #fffcf5;
  --bg-soft: #f5ebe0;
  --border-soft: #d4c9b8;
  --text-main: #3d352b;
  --text-muted: #8b7d6b;
}


.metric-card-vintage {
  background: var(--bg-main);
  border-radius: 12px;
  padding: 1.5rem;
  margin: 0.5rem 0;
  border: 1px solid #e8e1d4;
  box-shadow: 0 2px 8px rgba(61,53,43,.08);
  text-align: center;
}

.metric-value-vintage {
  font-family: 'Playfair Display', serif;
  font-size: 2.4rem;
  font-weight: 600;
  color: var(--text-main);
}

.metric-label-vintage {
  font-size: .85rem;
  letter-spacing: 1px;
  text-transform: uppercase;
  color: var(--text-muted);
}

/* SECTION DIVIDERS */
.section-divider-elegant {
  margin: 2.2rem 0 1.2rem;
  text-align: center;
  position: relative;
}

.section-divider-elegant::before,
.section-divider-elegant::after {
  content: '';
  position: absolute;
  top: 50%;
  width: 35%;
  height: 1px;
  background: linear-gradient(to right, transparent, var(--border-soft), transparent);
}

.section-divider-elegant::before { left: 0; }
.section-divider-elegant::after { right: 0; }

.section-title-elegant {
  font-family: 'Playfair Display', serif;
  font-size: 1.55rem;
  color: var(--text-main);
  background: #f5f1e8;
  padding: 0 1.2rem;
}

/* FORM CONTAINER */
.form-container-elegant {
  background: var(--bg-main);
  border-radius: 12px;
  padding: 1.7rem;
  border: 1px solid #e8e1d4;
  box-shadow: 0 2px 10px rgba(61,53,43,.08);
}

/*INPUTS (text / textarea / number / date / time) */
.stTextInput input,
.stTextArea textarea,
.stNumberInput input,
.stDateInput input,
.stTimeInput input {
  background: var(--bg-main) !important;
  color: var(--text-main) !important;
  border: 2px solid var(--border-soft) !important;
  border-radius: 10px !important;
  box-shadow: none !important;
}

/*  SELECTBOX INPUT (closed) */
div[data-baseweb="select"] > div {
  background: var(--bg-main) !important;
  border: 2px solid var(--border-soft) !important;
  border-radius: 10px !important;
  box-shadow: none !important;
}

div[data-baseweb="select"] span,
div[data-baseweb="select"] input {
  color: var(--text-main) !important;
}

/* SELECTBOX DROPDOWN (Category / Preferred Time)*/
div[data-baseweb="popover"] [role="listbox"] {
  background: var(--bg-main) !important;
  border: 2px solid var(--border-soft) !important;
  border-radius: 12px !important;
  box-shadow: none !important;
}

div[data-baseweb="popover"] [role="option"] {
  background: var(--bg-main) !important;
  color: var(--text-main) !important;
}

div[data-baseweb="popover"] [role="option"]:hover,
div[data-baseweb="popover"] [aria-selected="true"] {
  background: var(--bg-soft) !important;
}

/* DATE PICKER (calendar popup) */
div[data-baseweb="calendar"] {
  background: var(--bg-main) !important;
  border: 2px solid var(--border-soft) !important;
  border-radius: 14px !important;
  box-shadow: none !important;
}

/* DATE PICKER HEADER (Month / Year / Arrows / Weekdays)*/
/* Top header bar */
div[data-baseweb="calendar"] header {
  background: var(--bg-main) !important;
  border-bottom: 1px solid var(--border-soft) !important;
}

/* Month + year text */
div[data-baseweb="calendar"] header h2,
div[data-baseweb="calendar"] header span {
  color: var(--text-main) !important;
  font-weight: 700 !important;
}

/* Navigation arrows */
div[data-baseweb="calendar"] header button {
  background: transparent !important;
  color: var(--text-main) !important;
  border-radius: 50% !important;
}

div[data-baseweb="calendar"] header button:hover {
  background: var(--bg-soft) !important;
}

/* Weekday labels (Su Mo Tu...) */
div[data-baseweb="calendar"] [role="columnheader"] {
  color: var(--text-muted) !important;
  font-weight: 700 !important;
}


div[data-baseweb="calendar"] * {
  color: var(--text-main) !important;
}

div[data-baseweb="calendar"] [role="gridcell"]:hover {
  background: var(--bg-soft) !important;
}


/* BUTTONS (single clean style) */
div.stButton > button,
div.stFormSubmitButton > button {
  background: var(--bg-main) !important;
  color: var(--text-main) !important;
  border: 2px solid var(--border-soft) !important;
  border-radius: 14px !important;
  font-weight: 700 !important;
  box-shadow: none !important;
}

div.stButton > button:hover,
div.stFormSubmitButton > button:hover {
  background: var(--bg-soft) !important;
  border-color: #8b7d6b !important;
}

/* DIVIDER */
.vintage-divider {
  height: 2px;
  background: rgba(61,53,43,.15);
}
/* MONTHLY OVERVIEW CALENDAR */

.calendar-day-vintage{
  background: var(--bg-main);
  border: 1px solid #e8e1d4;
  border-radius: 12px;
  padding: 0.6rem 0.7rem;
  min-height: 78px;
  margin: 0.35rem 0;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  transition: all 0.2s ease;
}

.calendar-day-vintage:hover{
  transform: translateY(-2px);
  box-shadow: 0 4px 14px rgba(61,53,43,0.12);
  border-color: #d4c9b8;
}

.calendar-day-vintage.today{
  border: 2px solid #8b7d6b;
  box-shadow: 0 4px 16px rgba(139,125,107,0.22);
}

.calendar-day-vintage.has-tasks{
  background: #fff7ea; /* subtle highlight if there are tasks */
}

.day-number-vintage{
  font-weight: 800;
  color: var(--text-main);
  font-size: 0.95rem;
  line-height: 1.1;
}

.task-dot{
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 999px;
  margin-right: 4px;
  margin-top: 3px;
  opacity: 0.95;
}

.task-dot.high{ background: #ff6b6b; }
.task-dot.medium{ background: #f7b731; }
.task-dot.low{ background: #26de81; }

.calendar-empty-cell{
  min-height: 78px;
  margin: 0.35rem 0;
}



</style>
""",
unsafe_allow_html=True
)

# TASK FLOW CONFIG (optional overrides)
TaskFlowConfig.MAX_TASKS_PER_COLUMN = 15  # Show max 15 per column
TaskFlowConfig.MAX_ACTIVE_TASKS = 20      # Warning when >20 active
TaskFlowConfig.AUTO_ARCHIVE_COMPLETED_DAYS = 14  # Keep completed for 2 weeks

# SMART DASHBOARD DATA 
dashboard_data = get_dashboard_data()
display_tasks = dashboard_data["tasks"]
metrics = dashboard_data["metrics"]
recommendations = dashboard_data["recommendations"]


# Load full data + stats (used for analytics, calendar, exports)
all_tasks = get_tasks()
task_stats = get_task_statistics()
mood_stats = get_mood_statistics(days=30)
mae_stats = calculate_mae()

# METRICS
st.markdown('<div class="vintage-divider"></div>', unsafe_allow_html=True)

# Enhanced metrics (includes workload)
metric_cols = st.columns(7)

metrics_data = [
    {"label": "Active Tasks", "value": metrics.get("total_active", 0), "icon": "📋"},
    {"label": "Pending", "value": metrics.get("pending_count", 0), "icon": "⏳"},
    {"label": "Overdue", "value": metrics.get("overdue_count", 0), "icon": "🚨"},
    {"label": "Due Today", "value": metrics.get("due_today_count", 0), "icon": "📅"},
    {
        "label": "Workload",
        "value": str(metrics.get("workload_level", "light")).title(),
        "delta": f"{metrics.get('total_pending_minutes', 0)}m",
        "icon": "⚡",
    },
    {
        "label": "Completion",
        "value": f"{task_stats.get('completion_rate', 0):.0f}%",
        "icon": "✓",
    },
    {
        "label": "Avg Mood",
        "value": f"{mood_stats['avg_mood']:.1f}/5" if mood_stats.get("avg_mood") is not None else "N/A",
        "delta": "😊" if (mood_stats.get("avg_mood") or 0) >= 4 else "😐",
        "icon": "🌟",
    },
]

for col, metric in zip(metric_cols, metrics_data):
    with col:
        # Color code workload level
        if metric["label"] == "Workload":
            level = str(metrics.get("workload_level", "light"))
            if level == "overloaded":
                bg_color = "#fffcf5"
            elif level == "heavy":
                bg_color = "#fff4e6"
            elif level == "moderate":
                bg_color = "#e6f7ff"
            else:
                bg_color = "#f0ffe6"
        else:
            bg_color = "#fffcf5"

        st.markdown(
            f"""
            <div class="metric-card-vintage" style="background:{bg_color};">
                <div style="font-size: 1.7rem; margin-bottom: 0.3rem;">{metric['icon']}</div>
                <div class="metric-label-vintage">{metric['label']}</div>
                <div class="metric-value-vintage">{metric['value']}</div>
                {f'<div class="metric-delta-vintage">{metric["delta"]}</div>' if metric.get('delta') else ''}
            </div>
            """,
            unsafe_allow_html=True,
        )


# Smart recommendations panel (after metrics, before analytics)
if recommendations:
    st.markdown(
        '<div class="section-divider-elegant"><span class="section-title-elegant">🎯 Smart Recommendations</span></div>',
        unsafe_allow_html=True,
    )

    critical = [r for r in recommendations if r.get("type") == "critical"]
    warnings = [r for r in recommendations if r.get("type") in ["warning", "urgent"]]
    info = [r for r in recommendations if r.get("type") in ["info", "success"]]

    for rec in critical:
        st.error(f"{rec.get('icon','')} **{rec.get('title','')}** — {rec.get('message','')}")

    for rec in warnings:
        st.warning(f"{rec.get('icon','')} **{rec.get('title','')}** — {rec.get('message','')}")

    for rec in info:
        if rec.get("type") == "success":
            st.success(f"{rec.get('icon','')} **{rec.get('title','')}** — {rec.get('message','')}")
        else:
            st.info(f"{rec.get('icon','')} **{rec.get('title','')}** — {rec.get('message','')}")


# ANALYTICS (kept from your original main.py, re-wrapped in vintage containers)
st.markdown('<div class="section-divider-elegant"><span class="section-title-elegant">📈 Analytics & Insights</span></div>', unsafe_allow_html=True)

c1, c2 = st.columns(2)

with c1:
    st.markdown('<div class="chart-container-elegant">', unsafe_allow_html=True)
    st.markdown('<div class="chart-title">📊 Task Distribution</div>', unsafe_allow_html=True)

    priority_data = task_stats.get("by_priority", {})
    if priority_data:
        fig_priority = go.Figure(
            data=[
                go.Pie(
                    labels=list(priority_data.keys()),
                    values=list(priority_data.values()),
                    hole=0.45,
                )
            ]
        )
        fig_priority = apply_light_plotly(fig_priority)
        fig_priority.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig_priority, use_container_width=True)
        
    else:
        st.markdown('<div class="empty-state-elegant">No tasks yet to analyze.</div>', unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)

with c2:
    st.markdown('<div class="chart-container-elegant">', unsafe_allow_html=True)
    st.markdown('<div class="chart-title">😊 Mood & Productivity Trend</div>', unsafe_allow_html=True)

    mood_logs = get_recent_mood_logs(limit=30)
    if mood_logs:
        df_mood = pd.DataFrame(mood_logs)
        df_mood["date"] = pd.to_datetime(df_mood["date"])
        df_mood = df_mood.sort_values("date")
        df_mood["completion_rate"] = df_mood.apply(
            lambda x: (x["tasks_completed"] / x["tasks_total"] * 100) if x["tasks_total"] > 0 else 0,
            axis=1,
        )

        fig_mood = make_subplots(specs=[[{"secondary_y": True}]])
        fig_mood.add_trace(
            go.Scatter(x=df_mood["date"], y=df_mood["mood_score"], name="Mood", mode="lines+markers"),
            secondary_y=False,
        )
        fig_mood.add_trace(
            go.Scatter(x=df_mood["date"], y=df_mood["completion_rate"], name="Completion %", mode="lines+markers"),
            secondary_y=True,
        )
        fig_mood = apply_light_plotly(fig_mood)
        fig_mood.update_xaxes(title_text="Date")
        fig_mood.update_yaxes(title_text="Mood Score", secondary_y=False)
        fig_mood.update_yaxes(title_text="Completion %", secondary_y=True)
        fig_mood.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig_mood, use_container_width=True)
    else:
        st.markdown('<div class="empty-state-elegant">Start logging your mood to see trends.</div>', unsafe_allow_html=True)
        


    st.markdown("</div>", unsafe_allow_html=True)

# #############  Prediction accuracy (scatter)
st.markdown('<div class="chart-container-elegant">', unsafe_allow_html=True)
st.markdown('<div class="chart-title">🎯 Duration Prediction Accuracy</div>', unsafe_allow_html=True)

mae_stats = calculate_mae()
if mae_stats.get("sample_count", 0) > 0:
    df_pred = pd.DataFrame(mae_stats["predictions"])

    fig_pred = go.Figure()
    fig_pred.add_trace(
        go.Scatter(
            x=df_pred["predicted"],
            y=df_pred["actual"],
            mode="markers",
            text=df_pred["title"],
            hovertemplate="<b>%{text}</b><br>Predicted: %{x} min<br>Actual: %{y} min<extra></extra>",
        )
    )
    fig_pred = apply_light_plotly(fig_pred)
    max_val = max(df_pred["predicted"].max(), df_pred["actual"].max())
    fig_pred.add_trace(
        go.Scatter(x=[0, max_val], y=[0, max_val], mode="lines", name="Perfect Prediction", line=dict(dash="dash"))
    )
    fig_pred.update_layout(
        xaxis_title="Predicted Duration (min)",
        yaxis_title="Actual Duration (min)",
        height=360,
        margin=dict(l=10, r=10, t=10, b=10),
    )
    st.plotly_chart(fig_pred, use_container_width=True)

    st.info(
        f"MAE: **{mae_stats['mae']:.1f} min** · RMSE: **{mae_stats['rmse']:.1f} min** · Samples: **{mae_stats['sample_count']}**"
    )
else:
    st.markdown('<div class="empty-state-elegant">Complete tasks with actual duration to see accuracy.</div>', unsafe_allow_html=True)

st.markdown("</div>", unsafe_allow_html=True)


# MONTHLY CALENDAR OVERVIEW
st.markdown(
    '<div class="section-divider-elegant"><span class="section-title-elegant">📅 Monthly Overview</span></div>',
    unsafe_allow_html=True,
)

today = datetime.date.today()
c1, c2, c3 = st.columns([1, 2, 1])

with c1:
    if st.button("← Previous Month", use_container_width=True):
        if "current_month" not in st.session_state:
            st.session_state.current_month = today.replace(day=1)
        first_day = st.session_state.current_month
        st.session_state.current_month = (first_day - datetime.timedelta(days=1)).replace(day=1)
        st.rerun()

with c2:
    if "current_month" not in st.session_state:
        st.session_state.current_month = today.replace(day=1)

    current_month = st.session_state.current_month
    st.markdown(
        f"""
        <div style="text-align: center; font-family: 'Playfair Display', serif; font-size: 1.45rem; color: #3d352b;">
            {current_month.strftime('%B %Y')}
        </div>
        """,
        unsafe_allow_html=True,
    )

with c3:
    if st.button("Next Month →", use_container_width=True):
        if "current_month" not in st.session_state:
            st.session_state.current_month = today.replace(day=1)
        first_day = st.session_state.current_month
        if first_day.month == 12:
            st.session_state.current_month = first_day.replace(year=first_day.year + 1, month=1)
        else:
            st.session_state.current_month = first_day.replace(month=first_day.month + 1)
        st.rerun()

first_day = st.session_state.current_month
year = first_day.year
month = first_day.month
num_days = calendar.monthrange(year, month)[1]
first_weekday = first_day.weekday()  # 0=Mon

day_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
cols = st.columns(7)
for i, day_name in enumerate(day_names):
    cols[i].markdown(
        f"<div style='text-align:center;font-weight:700;color:#8b7d6b;font-size:0.9rem;'>{day_name}</div>",
        unsafe_allow_html=True,
    )

month_start = first_day.isoformat()
month_end = (first_day.replace(day=num_days)).isoformat()
month_tasks = [t for t in all_tasks if month_start <= t.get("due_date", "") <= month_end]

tasks_by_date: Dict[str, list] = {}
for task in month_tasks:
    d = task.get("due_date")
    if d:
        tasks_by_date.setdefault(d, []).append(task)

day = 1
for week in range(6):
    if day > num_days:
        break

    cols = st.columns(7)
    for weekday in range(7):
        # Align calendar to Sunday start
        if week == 0 and weekday < (first_weekday + 1) % 7:
            cols[weekday].markdown('<div class="calendar-empty-cell"></div>', unsafe_allow_html=True)
            continue

        if day > num_days:
            cols[weekday].markdown('<div class="calendar-empty-cell"></div>', unsafe_allow_html=True)
            continue

        current_date = datetime.date(year, month, day)
        date_str = current_date.isoformat()
        is_today = current_date == today
        day_tasks = tasks_by_date.get(date_str, [])

        today_class = "today" if is_today else ""
        has_tasks_class = "has-tasks" if day_tasks else ""

        task_dots = ""
        if day_tasks:
            high_count = len([t for t in day_tasks if t.get("priority") == "High"])
            medium_count = len([t for t in day_tasks if t.get("priority") == "Medium"])
            low_count = len([t for t in day_tasks if t.get("priority") == "Low"])

            task_dots += '<div style="margin-top:0.5rem;">'
            task_dots += "".join('<span class="task-dot high"></span>' for _ in range(min(high_count, 3)))
            task_dots += "".join('<span class="task-dot medium"></span>' for _ in range(min(medium_count, 3)))
            task_dots += "".join('<span class="task-dot low"></span>' for _ in range(min(low_count, 3)))
            task_dots += "</div>"

        cols[weekday].markdown(
            f"""
            <div class="calendar-day-vintage {today_class} {has_tasks_class}">
                <div class="day-number-vintage">{day}</div>
                {task_dots}
            </div>
            """,
            unsafe_allow_html=True,
        )

        day += 1

st.markdown('<div class="vintage-divider"></div>', unsafe_allow_html=True)


# ADD NEW TASK
st.markdown(
    '<div class="section-divider-elegant"><span class="section-title-elegant">➕ Add New Task</span></div>',
    unsafe_allow_html=True,
)

st.markdown('<div class="form-container-elegant">', unsafe_allow_html=True)

with st.form("task_form", clear_on_submit=False):
    col1, col2 = st.columns([2, 1])
    with col1:
        title = st.text_input("✍️ Task Title", placeholder="e.g., Study for database exam")
        description = st.text_area("📝 Description", height=90, placeholder="Add details about your task...")
    with col2:
        category = st.selectbox("📂 Category", options=["study", "work", "personal", "fitness", "other"], index=0)
        time_of_day_pref = st.selectbox("🕐 Preferred Time", options=["any", "morning", "afternoon", "evening", "night"], index=0)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        difficulty = st.slider("🎚️ Difficulty", 1, 5, 3)
    with c2:
        importance = st.slider("⭐ Importance", 1, 5, 4)
    with c3:
        due_date = st.date_input("📅 Due Date", value=today + datetime.timedelta(days=2), min_value=today)
    with c4:
        due_time = st.time_input("⏰ Due Time", value=datetime.time(23, 59))

    notes = st.text_area("📌 Notes (optional)", height=70, placeholder="Any additional information...")
    submitted = st.form_submit_button("🔮 Get AI Predictions & Schedule", use_container_width=True)

st.markdown("</div>", unsafe_allow_html=True)

if submitted and title.strip():
    days_until_due = max((due_date - today).days, 0)

    with st.spinner("🤖 AI is analyzing your task..."):
        result = predict_task(
            title=title,
            category=category if category != "other" else "personal",
            difficulty=difficulty,
            importance=importance,
            days_until_due=days_until_due,
        )

        predicted_duration = int(round(result["predicted_duration"]))
        predicted_priority = result["predicted_priority"]

        task_id = add_task(
            title=title,
            description=description,
            category=category,
            difficulty=difficulty,
            importance=importance,
            due_date=due_date.isoformat(),
            due_time=due_time.strftime("%H:%M"),
            predicted_duration=predicted_duration,
            priority=predicted_priority,
            time_of_day_preference=time_of_day_pref,
            notes=notes,
        )

        st.session_state.latest_task = {
            "task_id": task_id,
            "title": title,
            "predicted_duration": predicted_duration,
            "predicted_priority": predicted_priority,
            "due_date": due_date.isoformat(),
        }
        st.session_state.pop(f"skip_split_{task_id}", None)

    st.success("✅ Task created successfully!")
    st.balloons()
    st.rerun()


# LATEST TASK: AI SUGGESTIONS + SPLIT
if "latest_task" in st.session_state:
    task_info = st.session_state.latest_task
    task_id_latest = task_info["task_id"]

    st.markdown('<div class="vintage-divider"></div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-divider-elegant"><span class="section-title-elegant">🎯 AI Analysis & Scheduling</span></div>',
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(
            f"""
            <div class="metric-card-vintage">
                <div style="font-size: 1.4rem;">⏱️</div>
                <div class="metric-label-vintage">Duration</div>
                <div class="metric-value-vintage">{task_info['predicted_duration']}m</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col2:
        p = task_info["predicted_priority"]
        p_class = "priority-high" if p == "High" else "priority-medium" if p == "Medium" else "priority-low"
        st.markdown(
            f"""
            <div class="metric-card-vintage">
                <div style="font-size: 1.4rem;">🏷️</div>
                <div class="metric-label-vintage">Priority</div>
                <div class="metric-value-vintage" style="font-size:1.7rem;">{p}</div>
                <div class="metric-delta-vintage"><span class="priority-badge-elegant {p_class}">{p}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col3:
        st.markdown(
            f"""
            <div class="metric-card-vintage">
                <div style="font-size: 1.4rem;">📅</div>
                <div class="metric-label-vintage">Due Date</div>
                <div class="metric-value-vintage" style="font-size:1.25rem;">{task_info['due_date']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Split suggestion
    if not st.session_state.get(f"skip_split_{task_id_latest}", False):
        task_obj = get_task_by_id(task_id_latest)
        if task_obj:
            split_result = split_task(task_obj)
            if split_result.get("should_split"):
                st.warning(f"⚠️ This task is {task_info['predicted_duration']} minutes long. Consider splitting it.")

                with st.expander("🔪 Split Task Suggestion", expanded=True):
                    st.info(get_subtask_summary(split_result))
                    for i, subtask in enumerate(split_result["subtasks"], 1):
                        st.markdown(f"{i}. **{subtask['title']}** — {subtask['predicted_duration']} min")

                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button("✂️ Split Task", key=f"split_{task_id_latest}", use_container_width=True):
                            for subtask in split_result["subtasks"]:
                                add_subtask(
                                    title=subtask["title"],
                                    description=subtask["description"],
                                    category=subtask["category"],
                                    difficulty=subtask["difficulty"],
                                    importance=subtask["importance"],
                                    due_date=subtask["due_date"],
                                    due_time=subtask["due_time"],
                                    predicted_duration=subtask["predicted_duration"],
                                    priority=subtask["priority"],
                                    parent_task_id=task_id_latest,
                                    subtask_order=subtask["subtask_order"],
                                    time_of_day_preference=subtask["time_of_day_preference"],
                                    notes=subtask["notes"],
                                )
                            mark_task_as_split(task_id_latest)
                            st.success("✅ Task split!")
                            del st.session_state.latest_task
                            st.rerun()

                    with b2:
                        if st.button("Keep Single Task", key=f"keep_single_{task_id_latest}", use_container_width=True):
                            st.session_state[f"skip_split_{task_id_latest}"] = True
                            st.rerun()

    # Scheduling suggestions
    with st.spinner("🔍 Finding best time slots..."):
        suggestions = suggest_schedule_for_task(task_id_latest, task_info["due_date"])

    if suggestions.get("has_suggestions"):
        st.markdown("### ⏰ Choose a Time Slot")

        for idx, alt in enumerate(suggestions["alternatives"]):
            score = alt["score"]
            if score >= 75:
                quality = "best"
                badge = "🌟 BEST MATCH"
            elif score >= 50:
                quality = "good"
                badge = "✨ GOOD FIT"
            else:
                quality = "available"
                badge = "📌 AVAILABLE"

            c1, c2 = st.columns([4, 1])
            with c1:
                st.markdown(
                    f"""
                    <div class="slot-card {quality}">
                        <span class="badge">{badge}</span>
                        <div class='slot-time'>📅 {alt.get('date', task_info['due_date'])} &nbsp; 🕒 {alt['start_time']} — {alt['end_time']}</div>
                        <div class="slot-reason">{alt['reason']}</div>
                        <div class="slot-score">Score: {score:.0f}/100</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with c2:
                if st.button("✅ Approve", key=f"approve_{idx}", use_container_width=True):
                    ok = schedule_task(task_id_latest, alt.get("date", task_info["due_date"]), alt["start_time"], alt["end_time"])
                    if ok:
                        st.success(f"🎉 Task scheduled for {alt['start_time']}–{alt['end_time']}!")
                        del st.session_state.latest_task
                        st.balloons()
                        st.rerun()
                    else:
                        st.error("❌ Failed to schedule task. Please try another slot.")

        if st.button("⏭️ Skip Scheduling (I'll do it later)", type="secondary", use_container_width=True):
            del st.session_state.latest_task
            st.info("Task saved without scheduling. You can schedule it later from the task list.")
            st.rerun()

    else:
        st.warning(
            f"⚠️ No available time slots found for **{task_info['due_date']}**.\n\n"
            "Try changing the due date, freeing up your schedule, or splitting the task."
        )
        if st.button("📅 Change Due Date", use_container_width=True):
            del st.session_state.latest_task
            st.rerun()


# TASK LIST (NEW DISPLAY: Board + List)
st.markdown(
    '<div class="section-divider-elegant"><span class="section-title-elegant">📋 Your Tasks</span></div>',
    unsafe_allow_html=True,
)

# --- Extra CSS for compact task cards ---
st.markdown(
    """
<style>
.task-card {
  background:#fffcf5;
  border:1px solid #e8e1d4;
  border-radius:14px;
  padding:0.9rem 1rem;
  margin:0.55rem 0;
  box-shadow:0 2px 8px rgba(61,53,43,0.06);
}
.task-title {
  font-family:'Playfair Display', serif;
  font-size:1.05rem;
  font-weight:700;
  color:#3d352b;
  margin:0 0 0.35rem 0;
}
.task-meta {
  color:#6b6255;
  font-size:0.88rem;
  margin:0.15rem 0;
}
.meta-row {
  display:flex;
  gap:0.5rem;
  flex-wrap:wrap;
  align-items:center;
}
.small-pill{
  display:inline-block;
  padding:0.15rem 0.55rem;
  border-radius:999px;
  font-size:0.72rem;
  font-weight:700;
  border:1px solid rgba(61,53,43,.12);
  background:rgba(255,255,255,.8);
  color:#3d352b;
}
.pill-due { background:#f5ebe0; }
.pill-cat { background:#e8f2f5; }
.pill-sched { background:#f3e5f5; }
</style>
""",
    unsafe_allow_html=True,
)

# Filters + search
f1, f2, f3, f4 = st.columns([1, 1, 1, 1.3])
with f1:
    status_filter = st.selectbox("Status", ["All", "Pending", "In Progress", "Completed", "Cancelled"], index=0)
with f2:
    priority_filter = st.selectbox("Priority", ["All", "High", "Medium", "Low"], index=0)
with f3:
    category_filter = st.selectbox("Category", ["All", "study", "work", "personal", "fitness", "other"], index=0)
with f4:
    q = st.text_input("Search", placeholder="Type to search title/description...", value="")

filtered_tasks = all_tasks
if status_filter != "All":
    filtered_tasks = [t for t in filtered_tasks if t.get("status") == status_filter]
if priority_filter != "All":
    filtered_tasks = [t for t in filtered_tasks if t.get("priority") == priority_filter]
if category_filter != "All":
    filtered_tasks = [t for t in filtered_tasks if t.get("category") == category_filter]
if q.strip():
    qq = q.lower().strip()
    filtered_tasks = [
        t for t in filtered_tasks
        if qq in (t.get("title","").lower())
        or qq in (t.get("description","").lower())
        or qq in (t.get("notes","").lower())
    ]

# ADD: Quick actions bar (after filters)
st.markdown('---')
quick_action_cols = st.columns(4)

with quick_action_cols[0]:
    if metrics.get("overdue_count", 0) > 0:
        if st.button(f"🚨 Show {metrics['overdue_count']} Overdue", use_container_width=True):
            st.session_state.quick_filter = "overdue"
            st.rerun()

with quick_action_cols[1]:
    if metrics.get("due_today_count", 0) > 0:
        if st.button(f"📅 Due Today ({metrics['due_today_count']})", use_container_width=True):
            st.session_state.quick_filter = "due_today"
            st.rerun()

with quick_action_cols[2]:
    if metrics.get("unscheduled_count", 0) > 0:
        if st.button(f"⏰ Unscheduled ({metrics['unscheduled_count']})", use_container_width=True):
            st.session_state.quick_filter = "unscheduled"
            st.rerun()

with quick_action_cols[3]:
    if st.button("🔄 Clear Filters", use_container_width=True):
        st.session_state.quick_filter = None
        st.rerun()


# ADD: Apply quick filters to your filtered_tasks
quick_filter = st.session_state.get("quick_filter")
if quick_filter == "overdue":
    today_q = datetime.date.today()
    filtered_tasks = [
        t for t in filtered_tasks
        if t.get("due_date")
        and datetime.date.fromisoformat(t["due_date"]) < today_q
        and t.get("status") in ["Pending", "In Progress"]
    ]
elif quick_filter == "due_today":
    today_q = datetime.date.today().isoformat()
    filtered_tasks = [
        t for t in filtered_tasks
        if t.get("due_date") == today_q
        and t.get("status") in ["Pending", "In Progress"]
    ]
elif quick_filter == "unscheduled":
    filtered_tasks = [
        t for t in filtered_tasks
        if not t.get("scheduled_start_time")
        and t.get("status") == "Pending"
    ]
if not filtered_tasks:
    st.markdown('<div class="empty-state-elegant">No tasks match your filters.</div>', unsafe_allow_html=True)
else:
    st.caption(f"Showing {len(filtered_tasks)} task(s)")

tab_board, tab_list = st.tabs(["🧩 Board", "📄 List"])

# Helpers
status_order = ["Pending", "In Progress", "Completed", "Cancelled"]

def priority_class(p: str) -> str:
    return "priority-high" if p == "High" else "priority-medium" if p == "Medium" else "priority-low"

def render_task_card(row):
    task_id = row["task_id"]
    title = row.get("title", "Untitled")
    priority = row.get("priority", "Low")
    p_class = priority_class(priority)
    due = row.get("due_date", "—")
    cat = row.get("category", "—")
    sched = ""
    if row.get("scheduled_start_time") and row.get("scheduled_end_time"):
        sched = f"{row['scheduled_start_time']}–{row['scheduled_end_time']}"

    st.markdown(
        f"""
        <div class="task-card">
          <div class="meta-row">
            <div class="task-title" style="flex:1;">{title}</div>
            <span class="priority-badge-elegant {p_class}">{priority}</span>
          </div>
          <div class="meta-row" style="margin-top:.2rem;">
            <span class="small-pill pill-due">📅 {due}</span>
            <span class="small-pill pill-cat">📂 {cat}</span>
            {f'<span class="small-pill pill-sched">🕐 {sched}</span>' if sched else ''}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Quick actions (no expander)
    a1, a2, a3 = st.columns([1, 1, 1.2])
    with a1:
        if st.button("Details", key=f"details_{task_id}", use_container_width=True):
            st.session_state.selected_task_id = task_id
    with a2:
        # quick move to next status
        current = row.get("status", "Pending")
        if current in status_order:
            idx = status_order.index(current)
            next_status = status_order[min(idx + 1, len(status_order)-1)]
        else:
            next_status = "In Progress"
        if st.button(f"→ {next_status}", key=f"next_{task_id}", use_container_width=True, disabled=(current==next_status)):
            update_task_status(task_id, next_status)
            if row.get("parent_task_id") is not None:
                update_parent_progress(row["parent_task_id"])
            st.rerun()
    with a3:
        if row.get("scheduled_start_time") and row.get("scheduled_end_time"):
            if st.button("Unschedule", key=f"uns_{task_id}", use_container_width=True):
                unschedule_task(task_id)
                st.rerun()
        else:
            if st.button("Suggest slot", key=f"sg_{task_id}", use_container_width=True):
                st.session_state[f"suggest_for_{task_id}"] = True
                st.session_state.selected_task_id = task_id
                st.rerun()

# --- Board view ---
with tab_board:
    cols = st.columns(4)

    # Smart board buckets (limits per column)
    status_order = ["Pending", "In Progress", "Completed", "Cancelled"]
    by_status = {}

    # Apply user filters FIRST
    user_filtered = filtered_tasks

    # Then apply smart limits per column
    for status in status_order:
        tasks_in_status = [t for t in user_filtered if t.get("status") == status]

        if status in ["Pending", "In Progress"]:
            # Prioritize by urgency (from task_flow_manager)
            tasks_in_status = sorted(tasks_in_status, key=lambda t: t.get("_urgency_score", calculate_task_urgency_score(t)), reverse=True)
            display_limit = TaskFlowConfig.MAX_TASKS_PER_COLUMN
            by_status[status] = tasks_in_status[:display_limit]

            if len(tasks_in_status) > display_limit:
                by_status[f"{status}_truncated"] = len(tasks_in_status) - display_limit
        else:
            def _safe_date_key(t):
                return (
                    t.get("completed_at")
                    or t.get("updated_at")
                    or t.get("created_at")
                    or ""
                )
            
            by_status[status] = sorted(
                tasks_in_status,
                key=_safe_date_key,
                reverse=True
            )[:10]


    for i, s in enumerate(status_order):
        with cols[i]:
            st.markdown(f"### {s}")
            bucket = by_status.get(s, [])

            if not bucket:
                st.caption("—")
            else:
                for row in bucket:
                    render_task_card(row)

                truncated = by_status.get(f"{s}_truncated", 0)
                if truncated > 0:
                    st.caption(f"➕ {truncated} more task(s) hidden. Use filters to view.")

# --- List view (table + inline status edit) ---
with tab_list:
    df = pd.DataFrame(filtered_tasks).copy()

    show_cols = [
        "task_id", "title", "status", "priority", "category", "due_date", "due_time",
        "predicted_duration", "scheduled_start_time", "scheduled_end_time"
    ]
    for c in show_cols:
        if c not in df.columns:
            df[c] = None
    df = df[show_cols]

    st.caption("Edit status/priority directly, then click Save changes.")
    edited = st.data_editor(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "task_id": st.column_config.NumberColumn("ID", disabled=True),
            "title": st.column_config.TextColumn("Title", disabled=True),
            "status": st.column_config.SelectboxColumn("Status", options=status_order),
            "priority": st.column_config.SelectboxColumn("Priority", options=["High", "Medium", "Low"]),
            "due_date": st.column_config.TextColumn("Due Date"),
            "due_time": st.column_config.TextColumn("Due Time"),
            "predicted_duration": st.column_config.NumberColumn("Pred (min)"),
            "scheduled_start_time": st.column_config.TextColumn("Start"),
            "scheduled_end_time": st.column_config.TextColumn("End"),
        },
        key="task_editor",
    )

    csave, cselect = st.columns([1, 2])
    with csave:
        if st.button("💾 Save changes", use_container_width=True):
            # Compare row by row with original df and apply updates
            original = df.set_index("task_id")
            new = edited.set_index("task_id")

            changed_ids = []
            for tid in new.index:
                if tid not in original.index:
                    continue
                if (
                    str(new.loc[tid, "status"]) != str(original.loc[tid, "status"])
                    or str(new.loc[tid, "priority"]) != str(original.loc[tid, "priority"])
                ):
                    update_task_status(int(tid), str(new.loc[tid, "status"]))
                    changed_ids.append(int(tid))

            if changed_ids:
                st.success(f"Updated {len(changed_ids)} task(s).")
                st.rerun()
            else:
                st.info("No changes detected.")
    with cselect:
        st.caption("Tip: use Board for fast review, List for bulk edits.")

# --- Details panel (single task only, clean) ---
if st.session_state.get("selected_task_id"):
    task_id = st.session_state.selected_task_id
    row = get_task_by_id(task_id)

    if row:
        st.markdown('<div class="vintage-divider"></div>', unsafe_allow_html=True)
        st.subheader("🔎 Task Details")

        left, right = st.columns([2, 1])
        with left:
            st.markdown(f"**Title:** {row.get('title','—')}")
            st.markdown(f"**Description:** {row.get('description') or 'No description'}")
            st.markdown(f"**Notes:** {row.get('notes') or '—'}")
            st.markdown(f"**Due:** {row.get('due_date','—')} at {row.get('due_time','23:59')}")
            st.markdown(f"**Category:** {row.get('category','—')}")

            if row.get("scheduled_start_time") and row.get("scheduled_end_time"):
                st.markdown(
                    f"<div class='scheduled-badge'>📅 Scheduled: {row['scheduled_start_time']} – {row['scheduled_end_time']}</div>",
                    unsafe_allow_html=True,
                )

            task_details = get_task_with_subtasks(task_id) or {"is_parent": False, "subtasks": [], "completion_progress": 0}
            if task_details.get("is_parent"):
                progress = float(task_details.get("completion_progress", 0))
                st.markdown("**Progress:**")
                st.progress(min(max(progress / 100.0, 0.0), 1.0))
                st.markdown("**Sub-tasks:**")
                for sub in task_details.get("subtasks", []):
                    st.markdown(f"- {sub['title']} ({sub['status']})")

        with right:
            st.metric("Priority", row.get("priority","Low"))
            st.metric("Duration", f"{row.get('predicted_duration', 0)} min")
            st.metric("Importance", f"{row.get('importance', 0)}/5")
            st.metric("Difficulty", f"{row.get('difficulty', 0)}/5")

            st.markdown("### ⚙️ Actions")
            new_status = st.selectbox(
                "Update status",
                options=status_order,
                index=status_order.index(row.get("status","Pending")) if row.get("status","Pending") in status_order else 0,
                key=f"detail_status_{task_id}",
            )
            if st.button("💾 Save Status", key=f"detail_save_{task_id}", use_container_width=True):
                update_task_status(task_id, new_status)
                if row.get("parent_task_id") is not None:
                    update_parent_progress(row["parent_task_id"])
                st.rerun()

            st.markdown("---")
            if row.get("scheduled_start_time") and row.get("scheduled_end_time"):
                if st.button("🧹 Unschedule", key=f"detail_uns_{task_id}", use_container_width=True):
                    unschedule_task(task_id)
                    st.rerun()
           
            if st.button("🧠 Suggest time slots", key=f"detail_suggest_{task_id}", use_container_width=True):
                st.session_state[f"suggest_for_{task_id}"] = True
                st.rerun()
                
            confirm_key = f"confirm_delete_{task_id}"
            if confirm_key not in st.session_state:
                st.session_state[confirm_key] = False
            delete_label = "🗑️ Delete task" if not st.session_state[confirm_key] else "🗑️ CLICK AGAIN to confirm delete"
            
            if st.button(delete_label, key=f"detail_delete_{task_id}", use_container_width=True):
                if not st.session_state[confirm_key]:
                    st.session_state[confirm_key] = True
                    st.warning("⚠️ Click again if you are sure about deleting this task.")
                    st.rerun()
                    
                else:
                    ok = delete_task(task_id)
                    st.session_state[confirm_key] = False
                    
                    if ok:
                        st.success("✅ Task deleted.")
                        st.session_state.selected_task_id = None
                    else:
                        st.error("❌ Failed to delete task.")
                        
                    st.rerun()



            st.markdown("---")
            if st.button("❎ Close details", use_container_width=True):
                st.session_state.selected_task_id = None
                st.rerun()

        # Keep your existing suggestion UI, but only when a task is selected
        if st.session_state.get(f"suggest_for_{task_id}", False):
            st.markdown("#### ⏰ AI Suggestions")
            with st.spinner("🔍 Checking your schedule..."):
                suggestions_existing = suggest_schedule_for_task(task_id, row.get("due_date", ""))

            if suggestions_existing.get("has_suggestions"):
                for i, alt in enumerate(suggestions_existing["alternatives"]):
                    score = alt["score"]
                    if score >= 75:
                        quality = "best"; badge = "🌟 BEST MATCH"
                    elif score >= 50:
                        quality = "good"; badge = "✨ GOOD FIT"
                    else:
                        quality = "available"; badge = "📌 AVAILABLE"

                    cc1, cc2 = st.columns([4, 1])
                    with cc1:
                        st.markdown(
                            f"""
                            <div class="slot-card {quality}">
                                <span class="badge">{badge}</span>
                                <div class="slot-time">🕐 {alt['start_time']} — {alt['end_time']}</div>
                                <div class="slot-reason">{alt['reason']}</div>
                                <div class="slot-score">Score: {score:.0f}/100</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    with cc2:
                        if st.button("✅ Approve", key=f"approve_existing_{task_id}_{i}", use_container_width=True):
                            ok = schedule_task(task_id, row.get("due_date", ""), alt["start_time"], alt["end_time"])
                            if ok:
                                st.success(f"Scheduled ✅ ({alt['start_time']}–{alt['end_time']})")
                                st.session_state.pop(f"suggest_for_{task_id}", None)
                                st.rerun()
                            else:
                                st.error("❌ Could not schedule (conflict or DB issue).")

                if st.button("❌ Close suggestions", key=f"close_suggest_{task_id}", use_container_width=True):
                    st.session_state.pop(f"suggest_for_{task_id}", None)
                    st.rerun()
            else:
                st.warning("No free slots found for this due date.")
                if st.button("❌ Close", key=f"close_no_slot_{task_id}", use_container_width=True):
                    st.session_state.pop(f"suggest_for_{task_id}", None)
                    st.rerun()



# Footer
st.markdown('<div class="vintage-divider"></div>', unsafe_allow_html=True)
st.caption("Tip: Log mood daily to unlock better insights in the Mood & Productivity chart ✨")
