import datetime
import json

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from database import init_db, add_mood_log, get_recent_mood_logs
from utils import load_vintage_css, create_vintage_header, apply_vintage_plotly


# ✅ MUST be first Streamlit call
st.set_page_config(
    page_title="Mood & Sleep Tracker",
    page_icon="🧠",
    layout="wide"
)

# Theme + header
load_vintage_css()
create_vintage_header(
    "Mood & Sleep Tracker",
    "Track your mood, energy, stress, and sleep daily. Insights adapt your scheduling."
)

# Initialize DB
init_db()

# ✅ Fix black +/- steppers on number_input
st.markdown(
    """
    <style>
    /* Number input steppers (+ / -) */
    div[data-testid="stNumberInput"] button,
    div[data-baseweb="input"] button {
        background: #fffcf5 !important;
        border: 1px solid #e8e1d4 !important;
        color: #3d352b !important;
        box-shadow: none !important;
    }
    div[data-testid="stNumberInput"] button:hover,
    div[data-baseweb="input"] button:hover {
        background: #f5f1e8 !important;
        border-color: #d4c9b8 !important;
    }
    div[data-testid="stNumberInput"] button svg,
    div[data-baseweb="input"] button svg {
        fill: #3d352b !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)

st.markdown("---")


# -----------------------------
# Helper functions for emojis
# -----------------------------
def get_mood_emoji(value):
    emojis = {1: "😢", 2: "😕", 3: "😐", 4: "🙂", 5: "😊"}
    return emojis.get(value, "😐")


def get_energy_emoji(value):
    emojis = {1: "🪫", 2: "🔋", 3: "🔋🔋", 4: "🔋🔋🔋", 5: "⚡"}
    return emojis.get(value, "🔋")


def get_stress_emoji(value):
    emojis = {1: "😌", 2: "😊", 3: "😐", 4: "😰", 5: "🤯"}
    return emojis.get(value, "😌")


def get_sleep_emoji(hours):
    if hours < 4:
        return "😴❌"
    elif hours < 6:
        return "😴⚠️"
    elif hours < 7:
        return "😴"
    elif hours < 9:
        return "😴✅"
    else:
        return "😴💤"


# -----------------------------
# Load logs + check if already logged today
# -----------------------------
today = datetime.date.today()
logs = get_recent_mood_logs(limit=30)
already_logged_today = any(log.get("date") == today.isoformat() for log in logs)

if already_logged_today:
    st.info("✅ You've already logged today! You can update your entry below.")


# -----------------------------
# Main logging form
# -----------------------------
with st.form("mood_form", clear_on_submit=True):
    st.subheader("📝 Today's Wellbeing Check-In")

    date = st.date_input("Date", value=today, max_value=today)

    st.markdown("### 😊 Emotional State")

    col1, col2 = st.columns([3, 1])
    with col1:
        mood = st.slider("Mood", 1, 5, 3, help="1 = Very low, 5 = Excellent")
    with col2:
        st.markdown(f"<h1 style='text-align:center;'>{get_mood_emoji(mood)}</h1>", unsafe_allow_html=True)

    col1, col2 = st.columns([3, 1])
    with col1:
        energy = st.slider("Energy Level", 1, 5, 3, help="1 = Exhausted, 5 = Super energetic")
    with col2:
        st.markdown(f"<h1 style='text-align:center;'>{get_energy_emoji(energy)}</h1>", unsafe_allow_html=True)

    col1, col2 = st.columns([3, 1])
    with col1:
        stress = st.slider("Stress Level", 1, 5, 2, help="1 = Very calm, 5 = Extremely stressed")
    with col2:
        st.markdown(f"<h1 style='text-align:center;'>{get_stress_emoji(stress)}</h1>", unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 😴 Sleep Quality")

    col1, col2, col3 = st.columns(3)

    with col1:
        sleep_hours = st.number_input(
            "Hours Slept",
            min_value=0.0,
            max_value=24.0,
            value=7.0,
            step=0.5,
            help="How many hours did you sleep last night?"
        )

    with col2:
        sleep_quality = st.slider(
            "Sleep Quality",
            min_value=1,
            max_value=5,
            value=3,
            help="1 = Terrible, 5 = Perfect"
        )

    with col3:
        st.markdown(f"<h1 style='text-align:center; margin-top:1rem;'>{get_sleep_emoji(sleep_hours)}</h1>",
                    unsafe_allow_html=True)

    quality_desc = {
        1: "😰 Very poor - Woke up many times",
        2: "😕 Poor - Had trouble falling asleep",
        3: "😐 Fair - Some interruptions",
        4: "🙂 Good - Mostly restful",
        5: "😊 Excellent - Deep and refreshing"
    }
    st.caption(quality_desc.get(sleep_quality, ""))

    if sleep_hours < 6:
        st.warning("⚠️ Less than 6 hours of sleep! This may affect your productivity and mood.")
    elif sleep_hours < 7:
        st.info("💤 Consider getting 7–9 hours for optimal performance.")
    elif sleep_hours > 10:
        st.info("💤 More than 10 hours — might indicate oversleeping or recovery need.")

    st.markdown("---")
    st.markdown("### 📊 Task Completion")

    col1, col2 = st.columns(2)
    with col1:
        tasks_completed = st.number_input("Tasks Completed", min_value=0, value=0, step=1)
    with col2:
        tasks_total = st.number_input("Total Tasks Planned", min_value=0, value=0, step=1)

    if tasks_total > 0:
        completion_rate_today = (tasks_completed / tasks_total) * 100
        st.progress(completion_rate_today / 100)
        st.caption(f"Completion rate: {completion_rate_today:.0f}%")

    st.markdown("---")
    notes = st.text_area(
        "Notes (optional)",
        height=80,
        placeholder="How was your day? Any challenges? What affected your sleep/mood?"
    )

    submitted = st.form_submit_button("💾 Save Entry", use_container_width=True)


# -----------------------------
# Handle submission (✅ store sleep in notes JSON — matches your DB schema)
# -----------------------------
if submitted:
    if date > today:
        st.error("⚠️ Cannot log for future dates!")
    else:
        enhanced_notes = {
            "user_notes": notes,
            "sleep_hours": sleep_hours,
            "sleep_quality": sleep_quality
        }

        add_mood_log(
            date=date.isoformat(),
            mood_score=int(mood),
            energy_level=int(energy),
            stress_level=int(stress),
            tasks_completed=int(tasks_completed),
            tasks_total=int(tasks_total),
            notes=json.dumps(enhanced_notes)
        )

        st.success(f"✅ Entry saved for {date.isoformat()}!")
        st.balloons()
        st.rerun()


# -----------------------------
# Analytics section
# -----------------------------
st.markdown("---")

logs = get_recent_mood_logs(limit=30)

if not logs:
    st.info("📊 No entries yet. Add your first check-in above to start tracking!")
else:
    # Parse sleep from notes JSON (backward compatible)
    for log in logs:
        try:
            note_data = json.loads(log.get("notes", "{}") or "{}")
            log["sleep_hours"] = note_data.get("sleep_hours", None)
            log["sleep_quality"] = note_data.get("sleep_quality", None)
            log["user_notes"] = note_data.get("user_notes", "")
        except Exception:
            log["sleep_hours"] = None
            log["sleep_quality"] = None
            log["user_notes"] = log.get("notes", "")

    st.subheader("📈 Quick Insights")

    total_days = len(logs)
    avg_mood = sum(l["mood_score"] for l in logs) / total_days
    avg_energy = sum(l["energy_level"] for l in logs) / total_days
    avg_stress = sum(l["stress_level"] for l in logs) / total_days

    sleep_logs = [l for l in logs if l["sleep_hours"] is not None]
    avg_sleep = (sum(l["sleep_hours"] for l in sleep_logs) / len(sleep_logs)) if sleep_logs else None
    avg_sleep_quality = (sum(l["sleep_quality"] for l in sleep_logs) / len(sleep_logs)) if sleep_logs else None

    total_completed = sum(l["tasks_completed"] for l in logs)
    total_planned = sum(l["tasks_total"] for l in logs)
    completion_rate = (total_completed / total_planned * 100) if total_planned > 0 else 0

    col1, col2, col3, col4, col5, col6 = st.columns(6)

    with col1:
        st.metric("Days Tracked", total_days)
    with col2:
        st.metric("Avg Mood", f"{avg_mood:.1f}/5")
    with col3:
        st.metric("Avg Energy", f"{avg_energy:.1f}/5")
    with col4:
        st.metric("Avg Sleep", f"{avg_sleep:.1f}h" if avg_sleep is not None else "N/A")
    with col5:
        st.metric("Sleep Quality", f"{avg_sleep_quality:.1f}/5" if avg_sleep_quality is not None else "N/A")
    with col6:
        st.metric("Completion", f"{completion_rate:.0f}%")

    if len(logs) >= 3:
        recent_mood = sum(l["mood_score"] for l in logs[:3]) / 3
        older_mood = sum(l["mood_score"] for l in logs[-3:]) / 3

        if recent_mood > older_mood + 0.5:
            st.success("📈 Your mood has been improving! Keep it up!")
        elif recent_mood < older_mood - 0.5:
            st.warning("📉 Mood declining. Consider more sleep, breaks, or lighter tasks.")
        else:
            st.info("➡️ Mood looks stable.")

    st.markdown("---")
    st.subheader("📊 Trends & Correlations")

    df = pd.DataFrame([dict(l) for l in logs])
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")

    df["completion_rate"] = df.apply(
        lambda x: (x["tasks_completed"] / x["tasks_total"] * 100) if x["tasks_total"] > 0 else 0,
        axis=1
    )

    # ✅ Build subplot ONCE, add traces, THEN style + render ONCE
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=(
            "Mood, Energy & Stress Over Time",
            "Sleep Hours & Quality",
            "Task Completion Rate",
            "Sleep vs Energy Correlation"
        ),
        specs=[
            [{"type": "scatter"}, {"type": "scatter"}],
            [{"type": "bar"}, {"type": "scatter"}]
        ],
        vertical_spacing=0.12,
        horizontal_spacing=0.10
    )

    # Plot 1
    fig.add_trace(go.Scatter(x=df["date"], y=df["mood_score"], name="Mood", mode="lines+markers"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df["date"], y=df["energy_level"], name="Energy", mode="lines+markers"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df["date"], y=df["stress_level"], name="Stress", mode="lines+markers",
                             line=dict(dash="dash")), row=1, col=1)

    # Plot 2 (sleep may have Nones; Plotly will skip those points)
    fig.add_trace(go.Scatter(x=df["date"], y=df["sleep_hours"], name="Hours Slept", mode="lines+markers"), row=1, col=2)
    fig.add_trace(go.Scatter(x=df["date"], y=df["sleep_quality"], name="Sleep Quality", mode="lines+markers"), row=1, col=2)

    # Plot 3
    fig.add_trace(go.Bar(x=df["date"], y=df["completion_rate"], name="Completion %"), row=2, col=1)

    # Plot 4 (color scale vintage)
    fig.add_trace(
        go.Scatter(
            x=df["sleep_hours"],
            y=df["energy_level"],
            mode="markers",
            name="Sleep-Energy",
            marker=dict(
                size=10,
                color=df["mood_score"],
                colorscale=[
                    [0.0, "#f2e6d8"],
                    [0.5, "#8b7d6b"],
                    [1.0, "#3d352b"],
                ],
                showscale=True,
                colorbar=dict(title="Mood", x=1.12)
            ),
            text=df["date"].dt.strftime("%Y-%m-%d"),
            hovertemplate="<b>%{text}</b><br>Sleep: %{x}h<br>Energy: %{y}/5<extra></extra>"
        ),
        row=2, col=2
    )

    fig.update_yaxes(title_text="Score (1–5)", row=1, col=1, range=[0, 6])
    fig.update_yaxes(title_text="Hours / Quality", row=1, col=2)
    fig.update_yaxes(title_text="Completion %", row=2, col=1)
    fig.update_yaxes(title_text="Energy Level", row=2, col=2, range=[0, 6])

    fig.update_layout(height=720, showlegend=True)
    fig = apply_vintage_plotly(fig)
    st.plotly_chart(fig, use_container_width=True)

    # Personalized insights
    if len(df) >= 5:
        st.markdown("---")
        st.subheader("💡 Personalized Insights")

        try:
            corr_sleep_energy = df["sleep_hours"].corr(df["energy_level"])
            if pd.notna(corr_sleep_energy) and corr_sleep_energy > 0.3:
                st.info(f"💤 Sleep vs Energy correlation: {corr_sleep_energy:.2f}")
        except Exception:
            pass

        low_sleep_days = len(df[df["sleep_hours"] < 6])
        if low_sleep_days > len(df) * 0.3:
            st.warning(f"⚠️ {low_sleep_days} days with <6h sleep. Consider prioritizing rest!")

    # Recent history
    st.markdown("---")
    st.subheader("📅 Recent Entries")

    for log in logs[:7]:
        sleep_text = f"{log['sleep_hours']}h sleep" if log["sleep_hours"] is not None else "No sleep data"

        with st.expander(f"📆 {log['date']} - {get_mood_emoji(log['mood_score'])} Mood: {log['mood_score']}/5 | 😴 {sleep_text}"):
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Mood", f"{log['mood_score']}/5")
            c2.metric("Energy", f"{log['energy_level']}/5")
            c3.metric("Sleep", f"{log['sleep_hours']}h" if log["sleep_hours"] is not None else "N/A")
            c4.metric("Quality", f"{log['sleep_quality']}/5" if log["sleep_quality"] is not None else "N/A")

            if log["tasks_total"] > 0:
                rate = (log["tasks_completed"] / log["tasks_total"] * 100)
                st.write(f"**Tasks:** {log['tasks_completed']}/{log['tasks_total']} ({rate:.0f}%)")

            if log.get("user_notes"):
                st.write(f"**Notes:** {log['user_notes']}")

st.markdown("---")
st.info("""
💡 **Tips for better tracking:**
- Log consistently (e.g., before bed)
- Be honest — this data helps scheduling adapt to you
- Track sleep quality, not just hours
- Use notes to spot patterns (coffee, stress, late screens, etc.)
""")
