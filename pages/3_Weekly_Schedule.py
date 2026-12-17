import datetime
import streamlit as st
from database import init_db, get_tasks, get_all_fixed_blocks
from scheduler import suggest_schedule_for_task, suggest_schedule_for_date
from io import BytesIO
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw, ImageFont
from utils import load_vintage_css
load_vintage_css()


def build_weekly_pdf_bytes(week_schedule, week_start, week_end):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4))
    W, H = landscape(A4)

    margin = 24
    header_h = 60
    grid_top = H - margin - header_h
    grid_bottom = margin
    grid_h = grid_top - grid_bottom
    col_w = (W - 2 * margin) / 7.0

    # Header
    title = f"Weekly Schedule ({week_start.strftime('%d %b')} – {week_end.strftime('%d %b %Y')})"
    c.setFont("Helvetica-Bold", 18)
    c.drawString(margin, H - margin - 22, title)
 

    # Draw column boxes + content
    for i in range(7):
        day = week_schedule[i]
        x0 = margin + i * col_w
        y0 = grid_bottom

        # Column border
        c.setStrokeColor(colors.HexColor("#d4c9b8"))
        c.setLineWidth(1)
        c.rect(x0, y0, col_w, grid_h, stroke=1, fill=0)

        # Day header background
        c.setFillColor(colors.HexColor("#fffcf5"))
        c.setStrokeColor(colors.HexColor("#d4c9b8"))
        c.rect(x0, grid_top - 34, col_w, 34, stroke=1, fill=1)

        # Day header text
        c.setFillColor(colors.HexColor("#3d352b"))
        c.setFont("Helvetica-Bold", 11)
        day_title = f"{day['day_name']}"
        date_title = day["date"].strftime("%d %b")
        c.drawString(x0 + 8, grid_top - 20, day_title)
        c.setFont("Helvetica", 9)
        c.setFillColor(colors.HexColor("#8b7d6b"))
        c.drawRightString(x0 + col_w - 8, grid_top - 20, date_title)

        # Content area
        y = grid_top - 44
        c.setFillColor(colors.HexColor("#3d352b"))

        def write_line(text, font="Helvetica", size=8.5, leading=11):
            nonlocal y
            if y < y0 + 14:
                return False
            c.setFont(font, size)
            c.drawString(x0 + 8, y, text[:55])  # trim to fit
            y -= leading
            return True

        # Fixed blocks
        c.setFillColor(colors.HexColor("#5d5347"))
        if not write_line("Fixed:", font="Helvetica-Bold", size=9):
            continue
        c.setFillColor(colors.HexColor("#3d352b"))

        if day["fixed_blocks"]:
            for fb in sorted(day["fixed_blocks"], key=lambda k: (k.get("start_time", "") or "")):
                start = (fb.get("start_time", "") or "")[:5]
                end = (fb.get("end_time", "") or "")[:5]
                title_fb = fb.get("title", "Untitled")
                line = f"• {start}–{end}  {title_fb}"
                if not write_line(line):
                    break
        else:
            write_line("• —", size=8)

        y -= 6

        # Tasks
        c.setFillColor(colors.HexColor("#5d5347"))
        if not write_line("Tasks:", font="Helvetica-Bold", size=9):
            continue
        c.setFillColor(colors.HexColor("#3d352b"))

        if day["tasks"]:
            for t in day["tasks"]:
                title_t = t.get("title", "Untitled Task")
                pr = (t.get("priority", "Medium") or "Medium")
                stt = (t.get("status", "Pending") or "Pending")
                line = f"• {title_t} [{pr}/{stt}]"
                if not write_line(line):
                    break
        else:
            write_line("• —", size=8)

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.getvalue()
def build_weekly_png_bytes(week_schedule, week_start, week_end):
    width, height = 2200, 1200
    bg = (255, 252, 245)
    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)

    # Fonts (safe fallback)
    try:
        f_title = ImageFont.truetype("arial.ttf", 44)
        f_day = ImageFont.truetype("arial.ttf", 28)
        f_txt = ImageFont.truetype("arial.ttf", 22)
    except:
        f_title = ImageFont.load_default()
        f_day = ImageFont.load_default()
        f_txt = ImageFont.load_default()

    margin = 40
    title = f"Weekly Schedule ({week_start.strftime('%d %b')} – {week_end.strftime('%d %b %Y')})"
    draw.text((margin, 20), title, fill=(61, 53, 43), font=f_title)

    top = 110
    col_w = (width - 2 * margin) // 7
    col_h = height - top - margin

    border = (212, 201, 184)
    txt = (61, 53, 43)
    muted = (139, 125, 107)

    for i in range(7):
        day = week_schedule[i]
        x0 = margin + i * col_w
        y0 = top

        # Column box
        draw.rectangle([x0, y0, x0 + col_w - 10, y0 + col_h], outline=border, width=2)

        # Header
        header_h = 55
        draw.rectangle([x0, y0, x0 + col_w - 10, y0 + header_h], outline=border, width=2)
        draw.text((x0 + 12, y0 + 12), day["day_name"], fill=txt, font=f_day)
        draw.text((x0 + col_w - 120, y0 + 16), day["date"].strftime("%d %b"), fill=muted, font=f_txt)

        y = y0 + header_h + 10

        def line(s, color=txt):
            nonlocal y
            if y > y0 + col_h - 30:
                return
            draw.text((x0 + 12, y), s, fill=color, font=f_txt)
            y += 28

        line("Fixed:", muted)
        if day["fixed_blocks"]:
            for fb in sorted(day["fixed_blocks"], key=lambda k: (k.get("start_time", "") or "")):
                start = (fb.get("start_time", "") or "")[:5]
                end = (fb.get("end_time", "") or "")[:5]
                title_fb = fb.get("title", "Untitled")
                line(f"• {start}-{end} {title_fb}")
        else:
            line("• —", muted)

        y += 10
        line("Tasks:", muted)
        if day["tasks"]:
            for t in day["tasks"]:
                title_t = t.get("title", "Untitled Task")
                line(f"• {title_t}")
        else:
            line("• —", muted)

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

st.set_page_config(
    page_title="Classic Weekly Schedule",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Initialize database (after config)
init_db()


# Apply light background + base theme fixes
st.markdown(
    """
<style>
    .stApp {
        background: linear-gradient(135deg,
            #f5f1e8 0%,
            #f0ebe0 25%,
            #f5f1e8 50%,
            #f0ebe0 75%,
            #f5f1e8 100%) !important;
        background-size: 400% 400%;
        animation: gradient 15s ease infinite;
    }

    /* Remove black header bar */
    header[data-testid="stHeader"] {
        background: transparent !important;
    }

    /* Force light theme colors everywhere */
    :root {
        color-scheme: light !important;
    }

    body {
        color: #3d352b !important;
        background: #f5f1e8 !important;
    }

    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #fffcf5 0%, #f5f1e8 100%) !important;
        border-right: 2px solid #e8e1d4;
    }

    [data-testid="stSidebar"] * {
        color: #3d352b !important;
    }
</style>
""",
    unsafe_allow_html=True,
)

# CSS Section
st.markdown(
    """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Crimson+Pro:wght@300;400;500;600&family=Inter:wght@300;400;500&family=Playfair+Display:wght@400;500;600&display=swap');

    .main { background: transparent; }

    .block-container {
        background: transparent;
        padding-top: 2rem;
    }

    @keyframes gradient {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }

    /* Elegant header with subtle texture */
    .main-header-container {
        background: linear-gradient(rgba(245, 241, 232, 0.95), rgba(245, 241, 232, 0.95)),
                    url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100"><path fill="%23d4c9b8" opacity="0.1" d="M0,0 L100,0 L100,100 L0,100 Z M20,20 Q40,10 60,20 T100,20 L100,80 Q80,90 60,80 T20,80 Z"/></svg>');
        padding: 2rem;
        border-radius: 0 0 20px 20px;
        border-bottom: 3px solid #d4c9b8;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 15px rgba(61, 53, 43, 0.1);
    }

    .main-header {
        font-family: 'Crimson Pro', serif !important;
        color: #3d352b;
        font-size: 3.2rem;
        text-align: center;
        margin-bottom: 0.5rem;
        letter-spacing: 0.5px;
        text-shadow: 1px 1px 2px rgba(61, 53, 43, 0.1);
    }

    .sub-header {
        font-family: 'Crimson Pro', serif;
        color: #6b6255;
        text-align: center;
        font-size: 1.3rem;
        font-weight: 300;
        letter-spacing: 1px;
        margin-bottom: 0;
    }

    /* Vintage paper card */
    .vintage-card {
        background: #fffcf5;
        border-radius: 12px;
        padding: 1.8rem;
        margin: 0.5rem 0;
        box-shadow:
            0 2px 8px rgba(61, 53, 43, 0.08),
            0 1px 0 rgba(255, 255, 255, 0.8) inset,
            0 -1px 0 rgba(61, 53, 43, 0.03) inset;
        border: 1px solid #e8e1d4;
        position: relative;
        font-family: 'Crimson Pro', serif;
        transition: all 0.3s ease;
        min-height: 450px;
    }

    .vintage-card:hover {
        box-shadow:
            0 6px 20px rgba(61, 53, 43, 0.12),
            0 1px 0 rgba(255, 255, 255, 0.8) inset;
        transform: translateY(-2px);
    }

    .today-ribbon {
        position: absolute;
        top: -10px;
        right: 20px;
        background: #8b7d6b;
        color: #fffcf5;
        padding: 5px 15px;
        font-family: 'Inter', sans-serif;
        font-size: 0.8rem;
        font-weight: 500;
        letter-spacing: 1px;
        border-radius: 4px 4px 0 0;
        box-shadow: 0 2px 4px rgba(61, 53, 43, 0.2);
        z-index: 1;
    }

    .day-header {
        font-family: 'Playfair Display', serif !important;
        color: #3d352b !important;
        font-size: 1.8rem !important;
        margin-bottom: 0.8rem !important;
        padding-bottom: 0.8rem !important;
        border-bottom: 1px solid #e8e1d4 !important;
        position: relative !important;
        background: transparent !important;
        background-color: transparent !important;
        -webkit-text-fill-color: #3d352b !important;
    }

    .day-header::after {
        content: '';
        position: absolute;
        bottom: -1px;
        left: 0;
        width: 60px;
        height: 2px;
        background: linear-gradient(90deg, #8b7d6b, #d4c9b8);
    }

    .vintage-card h3 {
        color: #3d352b !important;
        background: transparent !important;
        background-color: transparent !important;
        -webkit-text-fill-color: #3d352b !important;
    }

    .date-label {
        font-family: 'Inter', sans-serif;
        color: #8b7d6b;
        font-size: 0.9rem;
        letter-spacing: 0.5px;
        margin-top: -0.5rem;
        margin-bottom: 1.2rem;
    }

    .section-title {
        font-family: 'Playfair Display', serif;
        color: #5d5347;
        font-size: 1.2rem;
        margin-top: 1.8rem;
        margin-bottom: 1rem;
        padding-bottom: 0.5rem;
        border-bottom: 1px dashed #d4c9b8;
        position: relative;
    }

    .section-title::before {
        content: '✦';
        margin-right: 10px;
        color: #8b7d6b;
    }

    .schedule-item {
        background: #f9f7f2;
        border-radius: 8px;
        padding: 1rem;
        margin: 0.8rem 0;
        border-left: 4px solid #d4c9b8;
        transition: all 0.2s ease;
        position: relative;
    }

    .schedule-item:hover {
        background: #f5f1e8;
        border-left-color: #8b7d6b;
    }

    .time-indicator {
        display: inline-block;
        background: linear-gradient(135deg, #e8e1d4, #d4c9b8);
        color: #3d352b;
        padding: 0.3rem 0.8rem;
        border-radius: 15px;
        font-family: 'Inter', sans-serif;
        font-size: 0.85rem;
        font-weight: 500;
        margin-right: 0.8rem;
        box-shadow: 0 1px 3px rgba(61, 53, 43, 0.1);
        white-space: nowrap;
    }

    .status-tag {
        display: inline-block;
        padding: 0.2rem 0.7rem;
        border-radius: 12px;
        font-family: 'Inter', sans-serif;
        font-size: 0.75rem;
        font-weight: 500;
        letter-spacing: 0.3px;
        margin-right: 0.5rem;
        margin-top: 0.5rem;
    }

    .tag-high { background: #e8dcd4; color: #5d4037; border: 1px solid #d7ccc8; }
    .tag-medium { background: #e8e4d4; color: #5d5347; border: 1px solid #d4c9b8; }
    .tag-low { background: #e8e8d4; color: #5d5d47; border: 1px solid #c9c9b8; }
    .tag-pending { background: #f0ebe0; color: #6b6255; border: 1px dashed #d4c9b8; }
    .tag-in-progress { background: #e8e1d4; color: #5d5347; border: 1px solid #d4c9b8; }
    .tag-completed { background: #d4e8d4; color: #2e5d2e; border: 1px solid #c9d8c9; }
    .tag-cancelled { background: #f2d6d6; color: #6b2f2f; border: 1px solid #e2bcbc; }

    .corner-ornament {
        position: absolute;
        bottom: 10px;
        right: 10px;
        color: #e8e1d4;
        font-size: 1.5rem;
        opacity: 0.3;
    }

    .vintage-divider {
        height: 1px;
        background: linear-gradient(90deg,
            transparent 0%,
            #d4c9b8 20%,
            #d4c9b8 80%,
            transparent 100%);
        margin: 1.5rem 0;
    }

    .empty-state {
        text-align: center;
        padding: 2rem;
        color: #b8aea0;
        font-style: italic;
        font-family: 'Crimson Pro', serif;
        border: 1px dashed #e8e1d4;
        border-radius: 8px;
        background: #fcfaf5;
    }

    .week-nav {
        background: #fffcf5;
        border-radius: 10px;
        padding: 1rem;
        margin-bottom: 1.5rem;
        border: 1px solid #e8e1d4;
        font-family: 'Inter', sans-serif;
        text-align: center;
    }

    .week-nav strong { color: #3d352b; }

    @keyframes subtleGlow {
        0% { box-shadow: 0 2px 8px rgba(139, 125, 107, 0.1); }
        50% { box-shadow: 0 4px 20px rgba(139, 125, 107, 0.2); }
        100% { box-shadow: 0 2px 8px rgba(139, 125, 107, 0.1); }
    }

    .today-glow {
        animation: subtleGlow 3s infinite;
        border: 2px solid #8b7d6b;
    }

    p, div, span, h1, h2, h3, h4, h5, h6 {
        color: #3d352b !important;
    }

    .stMarkdown { color: #3d352b !important; }

    .stMarkdown h1, .stMarkdown h2, .stMarkdown h3,
    .stMarkdown h4, .stMarkdown h5, .stMarkdown h6 {
        color: #3d352b !important;
        background: transparent !important;
        background-color: transparent !important;
        -webkit-text-fill-color: #3d352b !important;
    }

    h1, h2, h3, h4, h5, h6 {
        color: #3d352b !important;
        background: transparent !important;
        background-color: transparent !important;
        -webkit-text-fill-color: #3d352b !important;
    }

    [style*="color"] { color: #3d352b !important; }

    [data-testid="column"] { padding: 0 0.4rem; }

    .summary-card {
        background: #fffcf5;
        border: 1px solid #e8e1d4;
        border-radius: 8px;
        padding: 1rem;
        text-align: center;
        font-family: 'Inter', sans-serif;
        transition: all 0.2s ease;
    }

    .summary-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(61, 53, 43, 0.1);
    }

    .summary-card.today {
        background: #f5f1e8;
        border: 2px solid #8b7d6b;
    }

    /* Buttons: match vintage theme */
    .stButton > button {
        background: #fffcf5 !important;
        color: #3d352b !important;
        border: 1px solid #d4c9b8 !important;
        border-radius: 10px !important;
        padding: 0.55rem 1rem !important;
        font-family: 'Inter', sans-serif !important;
        font-weight: 600 !important;
        box-shadow: 0 2px 6px rgba(61, 53, 43, 0.10) !important;
    }

    .stButton > button:hover {
        background: #f5f1e8 !important;
        border-color: #8b7d6b !important;
        transform: translateY(-1px);
    }

    .stButton > button:active {
        transform: translateY(0px);
    }
</style>
""",
    unsafe_allow_html=True,
)

# Font Awesome
st.markdown(
    """<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">""",
    unsafe_allow_html=True,
)

# Helpers
def safe_dict_list(rows):
    """Convert DB rows (sqlite3.Row etc.) to dicts safely."""
    if not rows:
        return []
    out = []
    for r in rows:
        if isinstance(r, dict):
            out.append(r)
        else:
            try:
                out.append(dict(r))
            except Exception:
                out.append({})
    return out


def is_sleep_block(fb: dict) -> bool:
    """Hide sleep blocks from display (case-insensitive)."""
    return (fb.get("block_type") or "").strip().lower() == "sleep"


def week_start_sunday(date_obj: datetime.date) -> datetime.date:
    """Return the Sunday of the week containing date_obj."""
    days_since_sunday = (date_obj.weekday() + 1) % 7
    return date_obj - datetime.timedelta(days=days_since_sunday)


# Header
st.markdown(
    """
<div class="main-header-container">
    <h1 class="main-header">Your Weekly Agenda</h1>
    <p class="sub-header">Timeless organization for modern productivity</p>
</div>
""",
    unsafe_allow_html=True,
)

# Week navigation (previous / next)
if "week_offset" not in st.session_state:
    st.session_state.week_offset = 0

today = datetime.date.today()
current_week_start = week_start_sunday(today)
week_start = current_week_start + datetime.timedelta(weeks=st.session_state.week_offset)
week_end = week_start + datetime.timedelta(days=6)
week_dates = [week_start + datetime.timedelta(days=i) for i in range(7)]
week_num = week_start.isocalendar()[1]

if st.session_state.week_offset == 0:
    week_label = "Current Week"
elif st.session_state.week_offset < 0:
    week_label = f"{abs(st.session_state.week_offset)} Week(s) Ago"
else:
    week_label = f"{st.session_state.week_offset} Week(s) Ahead"

nav_l, nav_c, nav_r = st.columns([1, 2, 1], vertical_alignment="center")

with nav_l:
    if st.button("← Previous Week", use_container_width=True):
        st.session_state.week_offset -= 1
        st.rerun()

with nav_c:
    st.markdown(
        f"""
<div class="week-nav">
  <strong>{week_label}</strong><br>
  <span>Week {week_num} • {week_start.strftime('%d %b')} – {week_end.strftime('%d %b, %Y')}</span>
</div>
""",
        unsafe_allow_html=True,
    )

with nav_r:
    if st.button("Next Week →", use_container_width=True):
        st.session_state.week_offset += 1
        st.rerun()

if st.session_state.week_offset != 0:
    if st.button("📍 Jump to Current Week", use_container_width=True):
        st.session_state.week_offset = 0
        st.rerun()


DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
DAY_ICONS = ["☉", "☾", "♂", "☿", "♃", "♀", "♄"]

# Load and prepare data
tasks = safe_dict_list(get_tasks())
fixed_blocks = safe_dict_list(get_all_fixed_blocks())

# Build schedule
week_schedule = {}
for i in range(7):
    date = week_dates[i]
    week_schedule[i] = {
        "date": date,
        "day_name": DAY_NAMES[i],
        "day_icon": DAY_ICONS[i],
        "fixed_blocks": [],
        "tasks": [],
        "is_today": (date == today),
    }

# Attach fixed blocks (EXCLUDING SLEEP)
for fb in fixed_blocks:
    if is_sleep_block(fb):
        continue

    if fb.get("recurring"):
        dow = fb.get("day_of_week")
        if isinstance(dow, int) and 0 <= dow <= 6:
            week_schedule[dow]["fixed_blocks"].append(fb)
    else:
        date_str = fb.get("specific_date")
        if date_str:
            try:
                d = datetime.date.fromisoformat(date_str)
                if week_start <= d <= week_end:
                    idx = (d - week_start).days
                    if 0 <= idx <= 6:
                        week_schedule[idx]["fixed_blocks"].append(fb)
            except Exception:
                pass

# Attach tasks
for t in tasks:
    date_str = t.get("due_date")
    if date_str:
        try:
            d = datetime.date.fromisoformat(date_str)
            if week_start <= d <= week_end:
                idx = (d - week_start).days
                if 0 <= idx <= 6:
                    week_schedule[idx]["tasks"].append(t)
        except Exception:
            pass

# Run auto-scheduler for each day (for the displayed week)
daily_suggestions = {}
for d in week_dates:
    d_str = d.isoformat()
    try:
        result = suggest_schedule_for_date(d_str)
    except Exception as e:
        result = {"date": d_str, "scheduled_tasks": [], "unscheduled_tasks": [], "error": str(e)}
    daily_suggestions[d_str] = result or {"date": d_str, "scheduled_tasks": [], "unscheduled_tasks": []}

# Display
st.markdown("### Weekly Overview")
st.markdown('<div class="vintage-divider"></div>', unsafe_allow_html=True)

cols = st.columns(7, gap="small")

for i, col in enumerate(cols):
    day_info = week_schedule[i]

    with col:
        today_class = "today-glow" if day_info["is_today"] else ""
        today_ribbon = '<div class="today-ribbon">TODAY</div>' if day_info["is_today"] else ""

        st.markdown(
            f"""
<div class="vintage-card {today_class}">
{today_ribbon}
<div style="background: transparent;">
  <h3 class="day-header" style="color: #3d352b !important; background: transparent !important;">
    {day_info["day_icon"]} {day_info["day_name"]}
  </h3>
</div>
<p class="date-label">{day_info["date"].strftime("%d %b")}</p>
""",
            unsafe_allow_html=True,
        )

        # Fixed commitments
        if day_info["fixed_blocks"]:
            st.markdown('<p class="section-title">Fixed Commitments</p>', unsafe_allow_html=True)

            for fb in sorted(day_info["fixed_blocks"], key=lambda x: (x.get("start_time", "") or "")):
                title = fb.get("title", "Untitled")
                start = (fb.get("start_time", "") or "")[:5]
                end = (fb.get("end_time", "") or "")[:5]
                block_type = (fb.get("block_type", "other") or "other").title()

                type_map = {
                    "Work": "💼",
                    "Class": "📚",
                    "Exam": "✏️",
                    "Appointment": "📅",
                    "Other": "📖",
                }
                icon = type_map.get(block_type, "📖")

                st.markdown(
                    f"""
<div class="schedule-item">
  <div style="display:flex;justify-content:space-between;align-items:start;flex-wrap:wrap;gap:0.5rem;">
    <div style="flex:1;min-width:120px;">
      <strong>{icon} {title}</strong><br>
      <small style="color:#8b7d6b;font-size:0.9em;">{block_type}</small>
    </div>
    <span class="time-indicator">{start}–{end}</span>
  </div>
</div>
""",
                    unsafe_allow_html=True,
                )
        else:
            st.markdown('<div class="empty-state">No commitments</div>', unsafe_allow_html=True)

        # Tasks due
        if day_info["tasks"]:
            st.markdown('<p class="section-title">Tasks Due</p>', unsafe_allow_html=True)

            for t in day_info["tasks"]:
                title = t.get("title", "Untitled Task")
                priority = (t.get("priority", "Medium") or "Medium").lower()
                status = (t.get("status", "Pending") or "Pending").lower()
                duration = t.get("predicted_duration", "?")
                category = (t.get("category", "other") or "other").title()
                task_id = t.get("task_id")

                cat_map = {
                    "Study": "📖",
                    "Work": "💼",
                    "Personal": "👤",
                    "Fitness": "💪",
                    "Other": "📌",
                }
                cat_icon = cat_map.get(category, "📌")

                # tags (ensure class exists)
                priority_class = priority if priority in {"high", "medium", "low"} else "medium"
                status_class = status.replace(" ", "-")
                if status_class not in {"pending", "in-progress", "completed", "cancelled"}:
                    status_class = "pending"

                priority_tag = f'<span class="status-tag tag-{priority_class}">Priority: {priority_class.title()}</span>'
                status_tag = f'<span class="status-tag tag-{status_class}">{status.title()}</span>'

                                # AI suggestions (ONLY for pending tasks)
                suggestion_html = ""
                if status == "pending" and task_id is not None:
                    date_str = day_info["date"].isoformat()
                    suggestion = daily_suggestions.get(date_str, {})
                    scheduled_parts = [
                        part for part in (suggestion.get("scheduled_tasks", []) or [])
                        if part.get("task_id") == task_id
                    ]

                    if scheduled_parts:
                        slots_text = " | ".join(
                            f"{p.get('start_time','')}–{p.get('end_time','')}" for p in scheduled_parts
                        )
                        suggestion_html = f"""<div style="margin-top:0.5rem;padding:0.5rem;background:#f0e6ff;border-radius:6px;border-left:3px solid #9c88ff;">
<span style="font-size:0.75rem;color:#5a4a8f;font-weight:600;">
<i class="fas fa-magic"></i> AI SUGGESTION
</span>
<div style="margin-top:0.3rem;font-size:0.85em;color:#6b6255;">
{slots_text}
</div>
</div>"""
                    else:
                        unscheduled = suggestion.get("unscheduled_tasks", []) or []
                        if task_id in unscheduled:
                            suggestion_html = ""

                st.markdown(
                    f"""<div class="schedule-item">
<div style="margin-bottom:0.5rem;">
<strong>{cat_icon} {title}</strong><br>
<small style="color:#8b7d6b;font-size:0.9em;">{category}</small>
</div>
<div>
{priority_tag}
{status_tag}
<span style="color:#6b6255;font-size:0.85em;float:right;">
<i class="fas fa-clock"></i> {duration}m
</span>
</div>
{suggestion_html}
</div>""",
                    unsafe_allow_html=True,
                )
                
                
        else:
            st.markdown('<div class="empty-state">No tasks due</div>', unsafe_allow_html=True)

        st.markdown('<div class="corner-ornament">✦</div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

# Weekly summary
st.markdown('<div class="vintage-divider"></div>', unsafe_allow_html=True)
st.markdown("### 📊 Week Summary")

summary_cols = st.columns(7)
for i in range(7):
    day_info = week_schedule[i]
    with summary_cols[i]:
        tasks_count = len(day_info["tasks"])
        blocks_count = len(day_info["fixed_blocks"])  # already excludes sleep
        today_class = "today" if day_info["is_today"] else ""

        st.markdown(
            f"""
<div class="summary-card {today_class}">
  <div style="font-size: 1.2rem; color: #3d352b; margin-bottom: 0.5rem;">
    {day_info["day_icon"]}
  </div>
  <div style="font-weight: 500; color: #3d352b; margin-bottom: 0.3rem;">
    {DAY_NAMES[i][:3]}
  </div>
  <div style="color: #8b7d6b; font-size: 0.9rem;">
    {tasks_count} task{'s' if tasks_count != 1 else ''}<br>
    {blocks_count} block{'s' if blocks_count != 1 else ''}
  </div>
</div>
""",
            unsafe_allow_html=True,
        )


st.markdown("### 📤 Export (Printable)")

b1, b2 = st.columns(2)

pdf_bytes = build_weekly_pdf_bytes(week_schedule, week_start, week_end)
png_bytes = build_weekly_png_bytes(week_schedule, week_start, week_end)

with b1:
    st.download_button(
        "📄 Download PDF",
        data=pdf_bytes,
        file_name=f"weekly_schedule_{week_start}.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

with b2:
    st.download_button(
        "🖼️ Download PNG",
        data=png_bytes,
        file_name=f"weekly_schedule_{week_start}.png",
        mime="image/png",
        use_container_width=True,
    )


# ] footer
st.markdown(
    f"""
<div style="
    text-align: center;
    margin-top: 3rem;
    padding: 2rem;
    color: #8b7d6b;
    font-family: 'Crimson Pro', serif;
    font-size: 1.1rem;
    border-top: 1px solid #e8e1d4;
">
    <em>"A week well-planned is a life well-lived."</em><br>
    <span style="font-size: 0.9rem; margin-top: 0.5rem; display: block;">
        ✦ Classic Weekly Agenda • {today.strftime('%Y')} ✦
    </span>
</div>
""",
    unsafe_allow_html=True,
)


