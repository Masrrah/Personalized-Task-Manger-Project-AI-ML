# utils.py
import streamlit as st
from pathlib import Path


def load_vintage_css():
    """Load the vintage theme CSS from file"""
    css_file = Path(__file__).parent / "styles" / "vintage_theme.css"


    with open(css_file, encoding="utf-8") as f:
        st.markdown(
            f"<style>{f.read()}</style>",
            unsafe_allow_html=True
        )


def create_vintage_header(title, subtitle):
    """Create a vintage-styled header"""
    st.markdown(
        f"""
        <div class="main-header-container">
            <h1 class="main-header">{title}</h1>
            <p class="sub-header">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True
    )


def apply_vintage_plotly(fig):
    """Force Plotly charts to match the vintage light theme + colors."""

    vintage_colors = [
        "#8b7d6b",  # mood
        "#6b8e8e",  # energy
        "#c97c5d",  # stress
        "#5d5347",
        "#a6a57a",
        "#b08ea2",
    ]

    # Apply to all automatically
    for i, trace in enumerate(fig.data):
        color = vintage_colors[i % len(vintage_colors)]

        if trace.type in ["scatter", "scattergl"]:
            trace.line.color = color
            trace.marker.color = color

        elif trace.type == "bar":
            trace.marker.color = color

    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(255,252,245,0)",
        plot_bgcolor="rgba(255,252,245,0)",
        font=dict(color="#3d352b"),
        title_font=dict(color="#3d352b"),
        legend=dict(
            bgcolor="rgba(255,252,245,0.9)",
            bordercolor="#e8e1d4",
            borderwidth=1
        ),
        margin=dict(l=40, r=20, t=60, b=40)
    )

    fig.update_xaxes(
        gridcolor="#e8e1d4",
        zerolinecolor="#e8e1d4",
        tickfont=dict(color="#3d352b"),
        title_font=dict(color="#3d352b"),
    )

    fig.update_yaxes(
        gridcolor="#e8e1d4",
        zerolinecolor="#e8e1d4",
        tickfont=dict(color="#3d352b"),
        title_font=dict(color="#3d352b"),
    )

    return fig

