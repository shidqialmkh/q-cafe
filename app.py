"""Antarmuka web Q-Cafe untuk pemantauan antrean, rekomendasi gerai, dan analitik jam sibuk."""

from __future__ import annotations

from collections import deque
import html
import os
from pathlib import Path
import tempfile

import cv2
import numpy as np
import plotly.graph_objects as go
import streamlit as st

from modules.analytics import (
    agregasi_antrean_per_hari,
    agregasi_antrean_per_jam,
    load_history_df_safe,
    ringkasan_peak_hour,
)
from modules.database import (
    load_cafes_safe,
    reset_cafes_to_default,
    update_cafe_queue,
)
from modules.detector import QueueDetector, YOLO_AVAILABLE, buat_frame_simulasi
from modules.predictor import hitung_waktu_tunggu, perkaya_info_cafe
from modules.recommender import (
    KECEPATAN_JALAN_METER_PER_MENIT,
    LOKASI_MAHASISWA_PRESET,
    cari_gerai_terdekat,
    hitung_jarak_meter,
    rekomendasikan_cafe,
)

st.set_page_config(
    page_title="Q-Cafe | Papan Antrean Gerai Kampus",
    layout="wide",
)

THEME_TOKENS: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#F7F8F9",
        "panel": "#FFFFFF",
        "subtle": "#EEF0F2",
        "text": "#111315",
        "muted": "#495057",
        "border": "#5C646D",
        "divider": "#CED4DA",
        "accent": "#A63A00",
        "accent_hover": "#872F00",
        "accent_fg": "#FFFFFF",
        "accent_soft": "#FFF0E6",
        "lancar_fg": "#0F5132",
        "lancar_bg": "#E6F4EA",
        "lancar_bd": "#198754",
        "sedang_fg": "#5C3700",
        "sedang_bg": "#FFF3CD",
        "sedang_bd": "#B45309",
        "padat_fg": "#842029",
        "padat_bg": "#FCE8E6",
        "padat_bd": "#C92A2A",
        "chart_bar": "#343A40",
        "chart_peak": "#A63A00",
        "chart_grid": "#DEE2E6",
    },
    "dark": {
        "bg": "#101214",
        "panel": "#181B1F",
        "subtle": "#22262C",
        "text": "#F1F3F5",
        "muted": "#ADB5BD",
        "border": "#868E96",
        "divider": "#343A40",
        "accent": "#FB923C",
        "accent_hover": "#FDBA74",
        "accent_fg": "#101214",
        "accent_soft": "#2C1D11",
        "lancar_fg": "#A7F3D0",
        "lancar_bg": "#063626",
        "lancar_bd": "#34D399",
        "sedang_fg": "#FDE68A",
        "sedang_bg": "#3B2506",
        "sedang_bd": "#F59E0B",
        "padat_fg": "#FECACA",
        "padat_bg": "#451215",
        "padat_bd": "#F87171",
        "chart_bar": "#CED4DA",
        "chart_peak": "#FB923C",
        "chart_grid": "#2C323A",
    },
}

LABEL_SUMBER: dict[str, str] = {
    "simulasi": "SIMULASI",
    "kamera": "KAMERA",
    "pengelola": "PENGELOLA",
}


@st.cache_resource
def get_detector() -> QueueDetector:
    return QueueDetector(model_name="yolov8n.pt", confidence=0.4)


def init_session_state() -> None:
    if "theme_mode" not in st.session_state:
        st.session_state["theme_mode"] = "light"
    if "flash_notice" not in st.session_state:
        st.session_state["flash_notice"] = None
    if "video_running" not in st.session_state:
        st.session_state["video_running"] = False


def pop_flash_notice() -> str | None:
    pesan = st.session_state.get("flash_notice")
    st.session_state["flash_notice"] = None
    return pesan


def inject_transit_styles(mode: str) -> None:
    t = THEME_TOKENS[mode]
    st.markdown(
        f"""
        <style>
        :root {{
            --qc-bg: {t["bg"]};
            --qc-panel: {t["panel"]};
            --qc-subtle: {t["subtle"]};
            --qc-text: {t["text"]};
            --qc-muted: {t["muted"]};
            --qc-border: {t["border"]};
            --qc-divider: {t["divider"]};
            --qc-accent: {t["accent"]};
            --qc-accent-hover: {t["accent_hover"]};
            --qc-accent-fg: {t["accent_fg"]};
            --qc-accent-soft: {t["accent_soft"]};
            --qc-lancar-fg: {t["lancar_fg"]};
            --qc-lancar-bg: {t["lancar_bg"]};
            --qc-lancar-bd: {t["lancar_bd"]};
            --qc-sedang-fg: {t["sedang_fg"]};
            --qc-sedang-bg: {t["sedang_bg"]};
            --qc-sedang-bd: {t["sedang_bd"]};
            --qc-padat-fg: {t["padat_fg"]};
            --qc-padat-bg: {t["padat_bg"]};
            --qc-padat-bd: {t["padat_bd"]};
            color-scheme: {mode};
        }}

        html, body, .stApp {{
            background-color: var(--qc-bg) !important;
            color: var(--qc-text) !important;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        }}

        header[data-testid="stHeader"] {{
            background-color: var(--qc-bg) !important;
            border-bottom: 1px solid var(--qc-divider);
        }}

        header[data-testid="stHeader"] * {{
            color: var(--qc-text) !important;
        }}

        section[data-testid="stSidebar"] {{
            background-color: var(--qc-panel) !important;
            border-right: 1px solid var(--qc-border) !important;
        }}

        section[data-testid="stSidebar"] * {{
            color: var(--qc-text);
        }}

        .block-container {{
            padding-top: 4.5rem !important;
            padding-bottom: 3rem !important;
            max-width: 1220px !important;
        }}

        h1, h2, h3, h4, p, label, span, li {{
            color: var(--qc-text);
        }}

        .stCaption, [data-testid="stCaptionContainer"] p {{
            color: var(--qc-muted) !important;
        }}

        /* Affordances & keyboard focus (R-32, R-39) */
        a[href],
        button:not(:disabled),
        summary,
        select:not(:disabled),
        label,
        [role="button"]:not([aria-disabled="true"]),
        [role="radio"]:not([aria-disabled="true"]),
        [role="tab"]:not([aria-disabled="true"]),
        [data-baseweb="select"] {{
            cursor: pointer !important;
        }}

        button:disabled,
        input:disabled,
        select:disabled,
        [aria-disabled="true"] {{
            cursor: not-allowed !important;
            opacity: 0.65 !important;
        }}

        button:focus-visible,
        a:focus-visible,
        input:focus-visible,
        select:focus-visible,
        summary:focus-visible,
        [role="button"]:focus-visible,
        [role="radio"]:focus-visible,
        [role="tab"]:focus-visible,
        [tabindex]:focus-visible {{
            outline: 2px solid var(--qc-accent) !important;
            outline-offset: 2px !important;
        }}

        /* Touch targets >= 44px (R-03) */
        .stButton > button {{
            min-height: 44px !important;
            border-radius: 4px !important;
            font-weight: 600 !important;
            border: 1px solid var(--qc-border) !important;
            background-color: var(--qc-panel) !important;
            color: var(--qc-text) !important;
            padding: 0.5rem 1rem !important;
            transition: background-color 120ms ease, border-color 120ms ease;
        }}

        .stButton > button:hover:not(:disabled) {{
            background-color: var(--qc-subtle) !important;
            border-color: var(--qc-text) !important;
        }}

        .stButton > button[kind="primary"],
        .stButton > button[data-testid="stBaseButton-primary"] {{
            background-color: var(--qc-accent) !important;
            color: var(--qc-accent-fg) !important;
            border-color: var(--qc-accent) !important;
        }}

        .stButton > button[kind="primary"]:hover:not(:disabled),
        .stButton > button[data-testid="stBaseButton-primary"]:hover:not(:disabled) {{
            background-color: var(--qc-accent-hover) !important;
            border-color: var(--qc-accent-hover) !important;
            color: var(--qc-accent-fg) !important;
        }}

        /* Inputs, selectboxes (BaseWeb + Streamlit 1.67 combobox), spinbuttons, and dropdown portals (R-34) */
        div[data-testid="stSelectbox"] > div > div,
        div[data-testid="stSelectbox"] [data-baseweb="select"],
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div,
        div[data-testid="stSelectbox"] div:has(> input[role="combobox"]),
        div[data-testid="stSelectbox"] div:has(> [role="combobox"]),
        [data-baseweb="select"] > div,
        div[data-testid="stNumberInputContainer"],
        div[data-testid="stNumberInput"] [data-baseweb="input"],
        div[data-testid="stNumberInput"] [data-baseweb="input"] > div,
        div[data-testid="stNumberInput"] [data-baseweb="base-input"],
        [data-baseweb="input"],
        [data-baseweb="input"] > div,
        [data-baseweb="base-input"] {{
            min-height: 44px !important;
            background-color: var(--qc-panel) !important;
            color: var(--qc-text) !important;
            border-color: var(--qc-border) !important;
            border-radius: 4px !important;
        }}

        div[data-testid="stSelectbox"] input,
        div[data-testid="stSelectbox"] [role="combobox"],
        div[data-testid="stSelectbox"] button,
        div[data-testid="stSelectbox"] [data-baseweb="select"] *,
        [data-baseweb="select"] * {{
            background-color: var(--qc-panel) !important;
            color: var(--qc-text) !important;
            -webkit-text-fill-color: var(--qc-text) !important;
        }}

        div[data-testid="stSelectbox"] svg,
        [data-baseweb="select"] svg {{
            fill: var(--qc-text) !important;
            color: var(--qc-text) !important;
        }}

        div[data-testid="stNumberInput"] input,
        .stNumberInput input,
        [data-baseweb="base-input"] input {{
            color: var(--qc-text) !important;
            -webkit-text-fill-color: var(--qc-text) !important;
            caret-color: var(--qc-text) !important;
            background-color: var(--qc-panel) !important;
            min-height: 42px !important;
        }}

        div[data-testid="stNumberInput"] button,
        .stNumberInput button {{
            background-color: var(--qc-subtle) !important;
            color: var(--qc-text) !important;
            border-color: var(--qc-border) !important;
            min-width: 40px !important;
            min-height: 42px !important;
        }}

        div[data-testid="stNumberInput"] button svg,
        .stNumberInput button svg {{
            fill: var(--qc-text) !important;
        }}

        [data-baseweb="popover"],
        [data-baseweb="popover"] div,
        [data-baseweb="menu"],
        [role="listbox"],
        ul[role="listbox"] {{
            background-color: var(--qc-panel) !important;
            border-color: var(--qc-border) !important;
            color: var(--qc-text) !important;
        }}

        [role="option"],
        li[role="option"] {{
            background-color: var(--qc-panel) !important;
            color: var(--qc-text) !important;
            min-height: 40px !important;
        }}

        [role="option"]:hover,
        [role="option"][aria-selected="true"],
        li[role="option"]:hover,
        li[role="option"][aria-selected="true"] {{
            background-color: var(--qc-subtle) !important;
            color: var(--qc-text) !important;
        }}

        /* Radio navigation rows */
        .stRadio div[role="radiogroup"] {{
            gap: 0.45rem !important;
        }}

        .stRadio label[data-baseweb="radio"] {{
            min-height: 44px !important;
            padding: 0.45rem 0.65rem !important;
            border: 1px solid var(--qc-divider);
            border-radius: 4px;
            background-color: var(--qc-bg);
            align-items: center !important;
            margin-bottom: 0 !important;
        }}

        .stRadio label[data-baseweb="radio"]:has(input:checked) {{
            border-color: var(--qc-accent) !important;
            border-width: 2px !important;
            background-color: var(--qc-accent-soft) !important;
            font-weight: 600;
        }}

        /* File uploader & expander */
        [data-testid="stFileUploaderDropzone"] {{
            background-color: var(--qc-panel) !important;
            border: 1px dashed var(--qc-border) !important;
            border-radius: 6px !important;
            color: var(--qc-text) !important;
        }}

        [data-testid="stFileUploaderDropzone"] * {{
            color: var(--qc-text) !important;
        }}

        [data-testid="stFileUploaderDropzone"] button {{
            background-color: var(--qc-subtle) !important;
            border: 1px solid var(--qc-border) !important;
            min-height: 44px !important;
        }}

        div[data-testid="stExpander"],
        details[data-testid="stExpander"],
        [data-testid="stExpander"] details {{
            background-color: var(--qc-panel) !important;
            border: 1px solid var(--qc-border) !important;
            border-radius: 6px !important;
            color: var(--qc-text) !important;
        }}

        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary:hover,
        details[data-testid="stExpander"] > summary {{
            min-height: 48px !important;
            background-color: var(--qc-subtle) !important;
            color: var(--qc-text) !important;
            border-radius: 5px !important;
        }}

        [data-testid="stExpander"] summary *,
        details[data-testid="stExpander"] summary * {{
            color: var(--qc-text) !important;
            fill: var(--qc-text) !important;
        }}

        /* Clean Transit Board components */
        .qc-mono {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-variant-numeric: tabular-nums;
        }}

        .qc-shell-brand {{
            border-bottom: 2px solid var(--qc-text);
            padding-bottom: 0.75rem;
            margin-bottom: 1rem;
        }}

        .qc-shell-code {{
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            font-size: 0.78rem;
            letter-spacing: 0.04em;
            color: var(--qc-muted);
            font-weight: 600;
        }}

        .qc-shell-title {{
            font-size: 1.35rem;
            font-weight: 700;
            margin: 0.15rem 0 0.2rem 0;
            color: var(--qc-text);
        }}

        .qc-section-label {{
            font-size: 0.78rem;
            font-weight: 700;
            color: var(--qc-muted);
            margin: 1rem 0 0.4rem 0;
            letter-spacing: 0.03em;
        }}

        .qc-page-header {{
            border-bottom: 2px solid var(--qc-text);
            padding-bottom: 0.85rem;
            margin-bottom: 1.35rem;
        }}

        .qc-page-header h1 {{
            font-size: clamp(1.45rem, 2.4vw, 2rem) !important;
            line-height: 1.2 !important;
            margin: 0 0 0.35rem 0 !important;
            padding: 0 !important;
        }}

        .qc-page-header p {{
            margin: 0 !important;
            color: var(--qc-muted) !important;
            font-size: 0.96rem;
            max-width: 72ch;
        }}

        .qc-notice {{
            background-color: var(--qc-panel);
            border: 1px solid var(--qc-border);
            border-radius: 6px;
            padding: 0.85rem 1rem;
            margin-bottom: 1.15rem;
            font-size: 0.92rem;
        }}

        .qc-notice-ok {{
            border-color: var(--qc-lancar-bd);
            background-color: var(--qc-lancar-bg);
            color: var(--qc-lancar-fg);
        }}

        .qc-notice-warn {{
            border-color: var(--qc-sedang-bd);
            background-color: var(--qc-sedang-bg);
            color: var(--qc-sedang-fg);
        }}

        .qc-notice-err {{
            border-color: var(--qc-padat-bd);
            background-color: var(--qc-padat-bg);
            color: var(--qc-padat-fg);
        }}

        /* Focal spotlight ticket */
        .qc-spotlight {{
            background-color: var(--qc-panel);
            border: 2px solid var(--qc-accent);
            border-radius: 6px;
            padding: 1.15rem 1.3rem;
            margin: 1rem 0 1.5rem 0;
            display: grid;
            grid-template-columns: minmax(0, 1.7fr) minmax(210px, 0.9fr);
            gap: 1.25rem;
            align-items: center;
        }}

        .qc-spotlight-kicker {{
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            font-size: 0.8rem;
            font-weight: 700;
            color: var(--qc-muted);
            margin-bottom: 0.25rem;
        }}

        .qc-spotlight-name {{
            font-size: clamp(1.2rem, 2vw, 1.55rem);
            font-weight: 700;
            margin: 0 0 0.3rem 0;
            color: var(--qc-text);
        }}

        .qc-spotlight-meta {{
            font-size: 0.93rem;
            color: var(--qc-muted);
            margin: 0.4rem 0 0 0;
        }}

        .qc-spotlight-timebox {{
            background-color: var(--qc-subtle);
            border: 1px solid var(--qc-border);
            border-radius: 4px;
            padding: 0.85rem 1rem;
            text-align: right;
        }}

        .qc-spotlight-total {{
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            font-variant-numeric: tabular-nums;
            font-size: clamp(1.6rem, 2.8vw, 2.25rem);
            font-weight: 700;
            line-height: 1.1;
            color: var(--qc-text);
        }}

        .qc-spotlight-sub {{
            font-size: 0.83rem;
            color: var(--qc-muted);
            margin-top: 0.25rem;
        }}

        /* Status and source tags (2px radius per DESIGN.md, text + border) */
        .qc-tag {{
            display: inline-block;
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            font-size: 0.76rem;
            font-weight: 700;
            padding: 0.18rem 0.48rem;
            border-radius: 2px;
            border: 1px solid var(--qc-border);
            white-space: nowrap;
            vertical-align: middle;
        }}

        .qc-tag-lancar {{
            color: var(--qc-lancar-fg);
            background-color: var(--qc-lancar-bg);
            border-color: var(--qc-lancar-bd);
        }}

        .qc-tag-sedang {{
            color: var(--qc-sedang-fg);
            background-color: var(--qc-sedang-bg);
            border-color: var(--qc-sedang-bd);
        }}

        .qc-tag-padat {{
            color: var(--qc-padat-fg);
            background-color: var(--qc-padat-bg);
            border-color: var(--qc-padat-bd);
        }}

        .qc-tag-source {{
            color: var(--qc-muted);
            background-color: var(--qc-subtle);
            border-color: var(--qc-border);
        }}

        /* Transit departure board table with container-query reflow */
        .qc-board-wrap {{
            width: 100%;
            background-color: var(--qc-panel);
            border: 1px solid var(--qc-border);
            border-radius: 6px;
            overflow: hidden;
            container-type: inline-size;
        }}

        table.qc-board {{
            width: 100%;
            border-collapse: collapse;
            margin: 0;
            font-size: 0.92rem;
        }}

        table.qc-board thead th {{
            background-color: var(--qc-subtle);
            color: var(--qc-text);
            font-weight: 700;
            text-align: left;
            padding: 0.75rem 0.85rem;
            border-bottom: 2px solid var(--qc-border);
            font-size: 0.82rem;
        }}

        table.qc-board thead th.num,
        table.qc-board tbody td.num {{
            text-align: right;
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            font-variant-numeric: tabular-nums;
        }}

        table.qc-board tbody tr {{
            border-bottom: 1px solid var(--qc-divider);
        }}

        table.qc-board tbody tr:last-child {{
            border-bottom: none;
        }}

        table.qc-board tbody tr.outside-radius {{
            opacity: 0.78;
        }}

        table.qc-board tbody td {{
            padding: 0.8rem 0.85rem;
            vertical-align: middle;
            color: var(--qc-text);
        }}

        .qc-gerai-name {{
            font-weight: 700;
            color: var(--qc-text);
            display: block;
        }}

        .qc-gerai-loc {{
            font-size: 0.82rem;
            color: var(--qc-muted);
            display: block;
            margin-top: 0.1rem;
        }}

        /* Summary metric strip (4 -> 2 -> 1 responsive grid) */
        .qc-summary-strip {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.85rem;
            margin: 0.85rem 0 1.35rem 0;
        }}

        .qc-summary-cell {{
            background-color: var(--qc-panel);
            border: 1px solid var(--qc-border);
            border-radius: 6px;
            padding: 0.85rem 1rem;
        }}

        .qc-summary-label {{
            font-size: 0.82rem;
            color: var(--qc-muted);
            margin-bottom: 0.3rem;
        }}

        .qc-summary-val {{
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            font-variant-numeric: tabular-nums;
            font-size: 1.4rem;
            font-weight: 700;
            color: var(--qc-text);
        }}

        /* Intermediate tablet breakpoint: 641px - 1024px (antislop-layoutmobile) */
        @media (max-width: 1024px) {{
            .qc-summary-strip {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}
            .qc-spotlight {{
                grid-template-columns: 1fr;
            }}
            .qc-spotlight-timebox {{
                text-align: left;
            }}
        }}

        .qc-chart-heading {{
            font-size: 1.02rem;
            font-weight: 700;
            color: var(--qc-text);
            margin: 0.75rem 0 0.35rem 0;
        }}

        /* Container-aware table reflow whenever available board width <= 680px (e.g. tablet with sidebar open or phone) */
        @container (max-width: 680px) {{
            table.qc-board thead {{
                display: none;
            }}
            table.qc-board,
            table.qc-board tbody,
            table.qc-board tr,
            table.qc-board td {{
                display: block;
                width: 100%;
                box-sizing: border-box;
            }}
            table.qc-board tbody tr {{
                padding: 0.65rem 0.85rem;
                border-bottom: 2px solid var(--qc-border);
            }}
            table.qc-board tbody td {{
                padding: 0.32rem 0;
                display: flex;
                justify-content: space-between;
                align-items: baseline;
                gap: 0.75rem;
                text-align: right !important;
            }}
            table.qc-board tbody td.gerai-col {{
                display: block;
                text-align: left !important;
                padding-bottom: 0.5rem;
                margin-bottom: 0.35rem;
                border-bottom: 1px solid var(--qc-divider);
            }}
            table.qc-board tbody td::before {{
                content: attr(data-label);
                font-weight: 600;
                font-size: 0.8rem;
                color: var(--qc-muted);
                text-align: left;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            }}
            table.qc-board tbody td.gerai-col::before {{
                content: none;
            }}
        }}

        /* Mobile breakpoint: <= 760px */
        @media (max-width: 760px) {{
            .block-container {{
                padding-top: 3.9rem !important;
                padding-left: 0.9rem !important;
                padding-right: 0.9rem !important;
            }}
            .qc-summary-strip {{
                grid-template-columns: 1fr;
            }}
            table.qc-board thead {{
                display: none;
            }}
            table.qc-board,
            table.qc-board tbody,
            table.qc-board tr,
            table.qc-board td {{
                display: block;
                width: 100%;
                box-sizing: border-box;
            }}
            table.qc-board tbody tr {{
                padding: 0.65rem 0.85rem;
                border-bottom: 2px solid var(--qc-border);
            }}
            table.qc-board tbody td {{
                padding: 0.32rem 0;
                display: flex;
                justify-content: space-between;
                align-items: baseline;
                gap: 0.75rem;
                text-align: right !important;
            }}
            table.qc-board tbody td.gerai-col {{
                display: block;
                text-align: left !important;
                padding-bottom: 0.5rem;
                margin-bottom: 0.35rem;
                border-bottom: 1px solid var(--qc-divider);
            }}
            table.qc-board tbody td::before {{
                content: attr(data-label);
                font-weight: 600;
                font-size: 0.8rem;
                color: var(--qc-muted);
                text-align: left;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            }}
            table.qc-board tbody td.gerai-col::before {{
                content: none;
            }}
        }}

        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
                scroll-behavior: auto !important;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_notice(pesan: str, level: str = "info") -> None:
    kelas = {
        "ok": "qc-notice qc-notice-ok",
        "warn": "qc-notice qc-notice-warn",
        "err": "qc-notice qc-notice-err",
    }.get(level, "qc-notice")
    st.markdown(f'<div class="{kelas}" role="status">{html.escape(pesan)}</div>', unsafe_allow_html=True)


def render_sidebar(cafes: list[dict]) -> str:
    with st.sidebar:
        st.markdown(
            """
            <div class="qc-shell-brand">
                <div class="qc-shell-code">PAPAN INFORMASI GERAI</div>
                <div class="qc-shell-title">Q-Cafe</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="qc-section-label">NAVIGASI HALAMAN</div>', unsafe_allow_html=True)
        halaman = st.radio(
            "Pilih halaman tampilan:",
            options=[
                "Papan Antrean & Rekomendasi",
                "Deteksi Kamera & Simulasi ROI",
                "Analitik Jam Sibuk & Operasional",
            ],
            label_visibility="collapsed",
        )

        st.markdown('<div class="qc-section-label">TEMA TAMPILAN</div>', unsafe_allow_html=True)
        pilihan_tema = st.radio(
            "Pilih mode warna:",
            options=["Mode Terang (Kertas)", "Mode Gelap (Arang)"],
            index=0 if st.session_state["theme_mode"] == "light" else 1,
            label_visibility="collapsed",
        )
        tema_baru = "light" if pilihan_tema.startswith("Mode Terang") else "dark"
        if tema_baru != st.session_state["theme_mode"]:
            st.session_state["theme_mode"] = tema_baru
            st.rerun()

        st.markdown('<div class="qc-section-label">STATUS SUMBER DATA</div>', unsafe_allow_html=True)
        jml_simulasi = sum(1 for c in cafes if c.get("sumber_data", "simulasi") == "simulasi")
        jml_terukur = max(0, len(cafes) - jml_simulasi)
        st.caption(
            f"{jml_terukur} gerai diperbarui dari kamera/pengelola, "
            f"{jml_simulasi} gerai masih memakai angka simulasi awal."
        )
        if st.button("Pulihkan Data Contoh", use_container_width=True):
            reset_cafes_to_default()
            st.session_state["flash_notice"] = (
                "Data kelima gerai telah dikembalikan ke angka simulasi awal."
            )
            st.rerun()

    return halaman


def format_jam_ringkas(timestamp_str: str) -> str:
    bagian = str(timestamp_str).strip().split(" ")
    return bagian[-1] if bagian else "-"


def halaman_papan_antrean(cafes: list[dict], load_error: str | None) -> None:
    st.markdown(
        """
        <div class="qc-page-header">
            <h1>Papan Antrean & Rekomendasi Gerai</h1>
            <p>Bandingkan total waktu jalan kaki dan waktu antre dari posisimu saat ini sebelum menuju gerai kampus.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if load_error:
        render_notice(load_error, level="err")
        if st.button("Pulihkan Data Contoh Awal", type="primary"):
            reset_cafes_to_default()
            st.session_state["flash_notice"] = "Berkas data/cafes.json berhasil dipulihkan."
            st.rerun()
        return

    if not cafes:
        render_notice(
            "Belum ada daftar gerai di data/cafes.json. Klik tombol di bawah untuk memuat dataset contoh kampus.",
            level="warn",
        )
        if st.button("Muat Dataset Contoh Gerai", type="primary"):
            reset_cafes_to_default()
            st.session_state["flash_notice"] = "Dataset contoh 5 gerai kampus berhasil dimuat."
            st.rerun()
        return

    semua_simulasi = all(c.get("sumber_data", "simulasi") == "simulasi" for c in cafes)
    if semua_simulasi:
        render_notice(
            "Seluruh angka antrean di bawah berasal dari dataset contoh [SIMULASI]. "
            "Gunakan halaman Deteksi Kamera atau Panel Operasional untuk menggantinya dengan hasil pengukuran nyata.",
        )

    col_lok, col_rad, col_prio = st.columns([2, 2, 2])
    with col_lok:
        nama_lokasi = st.selectbox(
            "Titik keberangkatan saat ini",
            options=list(LOKASI_MAHASISWA_PRESET.keys()),
        )
        koordinat_user = LOKASI_MAHASISWA_PRESET[nama_lokasi]

    with col_rad:
        radius_cari = st.slider(
            "Batas jarak jalan kaki (meter)",
            min_value=100,
            max_value=600,
            value=450,
            step=50,
        )

    with col_prio:
        prioritas = st.selectbox(
            "Prioritas urutan rekomendasi",
            options=[
                "Seimbang (Waktu Jalan + Antre)",
                "Antrean Paling Singkat",
                "Jarak Paling Dekat",
            ],
        )

    if prioritas == "Antrean Paling Singkat":
        bobot_tunggu, bobot_jalan = 3.0, 0.4
    elif prioritas == "Jarak Paling Dekat":
        bobot_tunggu, bobot_jalan = 0.15, 5.0
    else:
        bobot_tunggu, bobot_jalan = 1.0, 1.0

    rekomendasi_dalam_radius = rekomendasikan_cafe(
        cafes=cafes,
        lokasi_user=koordinat_user,
        radius_maks_meter=float(radius_cari),
        bobot_waktu_tunggu=bobot_tunggu,
        bobot_waktu_jalan=bobot_jalan,
    )

    if not rekomendasi_dalam_radius:
        terdekat = cari_gerai_terdekat(cafes, koordinat_user)
        if terdekat:
            saran_radius = min(600, int(((terdekat["jarak_meter"] // 50) + 1) * 50))
            render_notice(
                f"Tidak ada gerai dalam radius {radius_cari} m dari {nama_lokasi}. "
                f"Gerai terdekat adalah {terdekat['nama']} pada jarak {terdekat['jarak_meter']} m; "
                f"geser batas jarak minimal ke {saran_radius} m untuk menampilkannya.",
                level="warn",
            )
    else:
        utama = rekomendasi_dalam_radius[0]
        tone_utama = html.escape(utama["tone_kepadatan"])
        kode_utama = html.escape(utama["kode_kepadatan"])
        sumber_utama = LABEL_SUMBER.get(utama["sumber_data"], "SIMULASI")
        st.markdown(
            f"""
            <section class="qc-spotlight" aria-label="Rekomendasi gerai tercepat">
                <div>
                    <div class="qc-spotlight-kicker">REKOMENDASI TERCEPAT DARI {html.escape(nama_lokasi.upper())}</div>
                    <div class="qc-spotlight-name">{html.escape(utama["nama"])}</div>
                    <div>
                        <span class="qc-tag qc-tag-{tone_utama}">{kode_utama}</span>
                        <span class="qc-tag qc-tag-source">{html.escape(sumber_utama)}</span>
                    </div>
                    <p class="qc-spotlight-meta">
                        Gedung {html.escape(utama["lokasi_gedung"])} ·
                        {utama["waktu_jalan_menit"]} mnt jalan kaki ({utama["jarak_meter"]} m) +
                        {utama["estimasi_tunggu_menit"]} mnt antre ({utama["jumlah_antrean"]} orang,
                        {utama["kasir_aktif"]}/{utama["total_kasir"]} kasir aktif)
                    </p>
                </div>
                <div class="qc-spotlight-timebox">
                    <div class="qc-spotlight-total">{utama["total_waktu_sampai_dilayani_menit"]} mnt</div>
                    <div class="qc-spotlight-sub">Total estimasi sampai dilayani</div>
                </div>
            </section>
            """,
            unsafe_allow_html=True,
        )

    st.subheader("Jadwal & Kepadatan Seluruh Gerai")

    semua_gerai_lengkap: list[dict] = []
    for raw in cafes:
        info = perkaya_info_cafe(raw)
        coord_cafe = (float(info.get("x_coord", 0)), float(info.get("y_coord", 0)))
        jarak_m = hitung_jarak_meter(koordinat_user, coord_cafe)
        waktu_jalan = round(jarak_m / KECEPATAN_JALAN_METER_PER_MENIT, 1)
        total_efektif = round(info["estimasi_tunggu_menit"] + waktu_jalan, 1)
        skor = round(
            (info["estimasi_tunggu_menit"] * bobot_tunggu) + (waktu_jalan * bobot_jalan),
            2,
        )
        info["jarak_meter"] = jarak_m
        info["waktu_jalan_menit"] = waktu_jalan
        info["total_waktu_sampai_dilayani_menit"] = total_efektif
        info["dalam_radius"] = jarak_m <= float(radius_cari)
        info["skor_urut"] = (0 if info["dalam_radius"] else 1, skor, total_efektif)
        semua_gerai_lengkap.append(info)

    semua_gerai_lengkap.sort(key=lambda item: item["skor_urut"])

    baris_html: list[str] = []
    for item in semua_gerai_lengkap:
        kelas_baris = "" if item["dalam_radius"] else ' class="outside-radius"'
        catatan_radius = "" if item["dalam_radius"] else " · Di luar batas jarak"
        tone = html.escape(item["tone_kepadatan"])
        kode = html.escape(item["kode_kepadatan"])
        sumber_lbl = LABEL_SUMBER.get(item["sumber_data"], "SIMULASI")
        jam_update = format_jam_ringkas(str(item.get("terakhir_diperbarui", "-")))

        baris_html.append(
            f"<tr{kelas_baris}>"
            f'<td class="gerai-col" data-label="Gerai">'
            f'<span class="qc-gerai-name">{html.escape(item["nama"])}</span>'
            f'<span class="qc-gerai-loc">{html.escape(item["lokasi_gedung"])}{catatan_radius}</span>'
            f"</td>"
            f'<td data-label="Status"><span class="qc-tag qc-tag-{tone}">{kode}</span></td>'
            f'<td class="num" data-label="Total Dilayani"><strong>{item["total_waktu_sampai_dilayani_menit"]} mnt</strong></td>'
            f'<td class="num" data-label="Antrean">{item["estimasi_tunggu_menit"]} mnt ({item["jumlah_antrean"]} org)</td>'
            f'<td class="num" data-label="Jarak Jalan">{item["jarak_meter"]} m ({item["waktu_jalan_menit"]} mnt)</td>'
            f'<td class="num" data-label="Kasir & Layanan">{item["kasir_aktif"]}/{item["total_kasir"]} · {item["rata_waktu_layanan_menit"]} mnt/org</td>'
            f'<td class="num" data-label="Sumber Data">'
            f'<span class="qc-tag qc-tag-source">{html.escape(sumber_lbl)}</span> '
            f'<span class="qc-mono">{html.escape(jam_update)}</span>'
            f"</td>"
            f"</tr>"
        )

    st.markdown(
        f"""
        <div class="qc-board-wrap">
            <table class="qc-board" aria-label="Tabel status antrean seluruh gerai kampus">
                <thead>
                    <tr>
                        <th scope="col">Gerai & Lokasi</th>
                        <th scope="col">Status</th>
                        <th scope="col" class="num">Total Dilayani</th>
                        <th scope="col" class="num">Estimasi Antre</th>
                        <th scope="col" class="num">Jarak Jalan</th>
                        <th scope="col" class="num">Kasir & Layanan</th>
                        <th scope="col" class="num">Sumber & Jam</th>
                    </tr>
                </thead>
                <tbody>
                    {"".join(baris_html)}
                </tbody>
            </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


def halaman_deteksi_kamera(cafes: list[dict], load_error: str | None) -> None:
    st.markdown(
        """
        <div class="qc-page-header">
            <h1>Deteksi Kamera & Simulasi ROI</h1>
            <p>Hitung jumlah pengunjung di dalam batas jalur antrean (Region of Interest) menggunakan OpenCV dan YOLOv8.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if load_error or not cafes:
        render_notice(
            load_error or "Data gerai belum tersedia. Pulihkan data contoh dari panel samping terlebih dahulu.",
            level="err",
        )
        return

    col_kontrol, col_layar = st.columns([1, 1.85])

    with col_kontrol:
        nama_ke_id = {c["nama"]: c["id"] for c in cafes}
        pilihan_nama_cafe = st.selectbox("Gerai yang dipantau", list(nama_ke_id.keys()))
        cafe_id_aktif = nama_ke_id[pilihan_nama_cafe]
        cafe_obj = next(c for c in cafes if c["id"] == cafe_id_aktif)

        sumber_input = st.radio(
            "Sumber citra antrean",
            options=[
                "Simulasi Area Antrean (Uji Coba ROI)",
                "Unggah Video Rekaman (.mp4 / .mov / .avi)",
                "Ambil Gambar Webcam",
            ],
        )

        st.markdown("#### Batas Zona Antrean (ROI)")
        c_x1, c_x2 = st.columns(2)
        with c_x1:
            roi_x1 = st.slider("Kiri", 0.05, 0.45, 0.16, 0.02)
            roi_y1 = st.slider("Atas", 0.05, 0.45, 0.14, 0.02)
        with c_x2:
            roi_x2 = st.slider("Kanan", 0.55, 0.98, 0.92, 0.02)
            roi_y2 = st.slider("Bawah", 0.55, 0.98, 0.90, 0.02)
        roi_ratios = (roi_x1, roi_y1, roi_x2, roi_y2)

    with col_layar:
        with st.spinner("Menyiapkan pendeteksi objek YOLOv8..."):
            detector = get_detector()

        if not YOLO_AVAILABLE:
            render_notice(
                "Paket ultralytics belum terpasang pada environment aktif. "
                "Mode simulasi tetap berjalan penuh; pasang ultralytics untuk inferensi YOLOv8 pada video dan webcam.",
                level="warn",
            )
        elif detector.load_error:
            render_notice(
                f"Bobot model YOLOv8 gagal dimuat ({detector.load_error}). Periksa berkas yolov8n.pt.",
                level="err",
            )

        if sumber_input == "Unggah Video Rekaman (.mp4 / .mov / .avi)":
            uploaded_video = st.file_uploader(
                "Pilih berkas video rekaman jalur antrean",
                type=["mp4", "mov", "avi"],
            )
            if uploaded_video is None:
                render_notice(
                    "Belum ada berkas video yang dipilih. Unggah rekaman .mp4, .mov, atau .avi, "
                    "lalu tekan Mulai Deteksi Video untuk menghitung median jumlah antrean.",
                )
            else:
                tombol_col1, tombol_col2 = st.columns(2)
                with tombol_col1:
                    mulai_video = st.button(
                        "Mulai Deteksi Video",
                        type="primary",
                        use_container_width=True,
                    )
                with tombol_col2:
                    hentikan_video = st.button(
                        "Hentikan Pemrosesan",
                        use_container_width=True,
                    )

                if hentikan_video:
                    st.session_state["video_running"] = False

                status_placeholder = st.empty()
                progress_placeholder = st.empty()
                frame_placeholder = st.empty()
                metric_placeholder = st.empty()

                if mulai_video:
                    st.session_state["video_running"] = True
                    akhiran = Path(uploaded_video.name).suffix or ".mp4"
                    with tempfile.NamedTemporaryFile(delete=False, suffix=akhiran) as tfile:
                        tfile.write(uploaded_video.getvalue())
                        temp_path = tfile.name

                    cap = cv2.VideoCapture(temp_path)
                    riwayat_deteksi: deque[int] = deque(maxlen=10)
                    try:
                        if not cap.isOpened():
                            render_notice(
                                "Berkas video tidak dapat dibuka oleh OpenCV. Pastikan codec video valid dan tidak rusak.",
                                level="err",
                            )
                        else:
                            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                            frame_idx = 0
                            while cap.isOpened() and st.session_state.get("video_running", True):
                                ret, frame = cap.read()
                                if not ret:
                                    break
                                frame_idx += 1
                                if frame_idx % 5 != 0:
                                    continue

                                status_placeholder.caption(
                                    f"Memproses frame ke-{frame_idx} dan menghitung orang di dalam zona ROI..."
                                )
                                if total_frames > 0:
                                    progress_placeholder.progress(min(1.0, frame_idx / total_frames))

                                annotated_rgb, jumlah_frame = detector.deteksi_frame(
                                    frame,
                                    roi_ratios=roi_ratios,
                                )
                                riwayat_deteksi.append(jumlah_frame)
                                jumlah_stabil = int(round(float(np.median(riwayat_deteksi))))

                                frame_placeholder.image(
                                    annotated_rgb,
                                    caption=(
                                        f"Frame #{frame_idx}: terdeteksi {jumlah_frame} orang "
                                        f"(median 10 sampel: {jumlah_stabil} orang)"
                                    ),
                                    use_container_width=True,
                                )
                                estimasi = hitung_waktu_tunggu(
                                    jumlah_stabil,
                                    cafe_obj["rata_waktu_layanan_menit"],
                                    cafe_obj["kasir_aktif"],
                                )
                                metric_placeholder.markdown(
                                    f'<div class="qc-notice">'
                                    f"Hitungan stabil: <strong class='qc-mono'>{jumlah_stabil} orang</strong> | "
                                    f"Estimasi waktu tunggu: <strong class='qc-mono'>{estimasi} menit</strong>"
                                    f"</div>",
                                    unsafe_allow_html=True,
                                )
                    finally:
                        cap.release()
                        st.session_state["video_running"] = False
                        status_placeholder.empty()
                        progress_placeholder.empty()
                        if os.path.exists(temp_path):
                            os.remove(temp_path)

                    if riwayat_deteksi:
                        jumlah_akhir = int(round(float(np.median(riwayat_deteksi))))
                        update_cafe_queue(
                            cafe_id=cafe_id_aktif,
                            jumlah_antrean_baru=jumlah_akhir,
                            sumber_data="kamera",
                        )
                        st.session_state["flash_notice"] = (
                            f"Pemrosesan video selesai. Antrean {pilihan_nama_cafe} diperbarui menjadi "
                            f"{jumlah_akhir} orang (sumber: KAMERA)."
                        )
                        st.rerun()

        elif sumber_input == "Ambil Gambar Webcam":
            img_file = st.camera_input("Ambil satu tangkapan gambar dari kamera perangkat")
            if img_file is None:
                render_notice(
                    "Izinkan akses kamera pada peramban lalu ambil tangkapan gambar untuk menghitung antrean di zona ROI."
                )
            else:
                file_bytes = np.asarray(bytearray(img_file.getvalue()), dtype=np.uint8)
                frame_bgr = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
                if frame_bgr is None:
                    render_notice(
                        "Tangkapan gambar dari webcam gagal didekode. Silakan ambil ulang gambar.",
                        level="err",
                    )
                else:
                    with st.spinner("Mendeteksi pengunjung pada gambar kamera..."):
                        annotated_rgb, jumlah_terdeteksi = detector.deteksi_frame(
                            frame_bgr,
                            roi_ratios=roi_ratios,
                        )
                    estimasi_cam = hitung_waktu_tunggu(
                        jumlah_terdeteksi,
                        cafe_obj["rata_waktu_layanan_menit"],
                        cafe_obj["kasir_aktif"],
                    )
                    st.image(
                        annotated_rgb,
                        caption=(
                            f"Hasil deteksi webcam pada {pilihan_nama_cafe}: "
                            f"{jumlah_terdeteksi} orang ({estimasi_cam} menit tunggu)"
                        ),
                        use_container_width=True,
                    )
                    if st.button("Simpan Hitungan Kamera", type="primary"):
                        update_cafe_queue(
                            cafe_id=cafe_id_aktif,
                            jumlah_antrean_baru=jumlah_terdeteksi,
                            sumber_data="kamera",
                        )
                        st.session_state["flash_notice"] = (
                            f"Antrean {pilihan_nama_cafe} disimpan sebesar {jumlah_terdeteksi} orang (sumber: KAMERA)."
                        )
                        st.rerun()

        else:
            jumlah_simulasi = st.slider(
                "Jumlah orang di dalam ROI simulasi",
                min_value=0,
                max_value=25,
                value=min(25, int(cafe_obj["jumlah_antrean"])),
            )
            frame_sim = buat_frame_simulasi(
                jumlah_orang=jumlah_simulasi,
                roi_ratios=roi_ratios,
            )
            estimasi_sim = hitung_waktu_tunggu(
                jumlah_simulasi,
                cafe_obj["rata_waktu_layanan_menit"],
                cafe_obj["kasir_aktif"],
            )
            st.image(
                frame_sim,
                caption=(
                    f"Pratinjau ROI ({roi_x1:.2f}, {roi_y1:.2f}) ke ({roi_x2:.2f}, {roi_y2:.2f}) "
                    f"dengan {jumlah_simulasi} orang (estimasi tunggu: {estimasi_sim} menit)"
                ),
                use_container_width=True,
            )
            if st.button("Simpan Angka Simulasi", type="primary"):
                update_cafe_queue(
                    cafe_id=cafe_id_aktif,
                    jumlah_antrean_baru=jumlah_simulasi,
                    sumber_data="simulasi",
                )
                st.session_state["flash_notice"] = (
                    f"Antrean simulasi {pilihan_nama_cafe} diperbarui menjadi {jumlah_simulasi} orang."
                )
                st.rerun()


def buat_grafik_jam(df_jam, mode: str) -> go.Figure:
    t = THEME_TOKENS[mode]
    nilai_maks = df_jam["rata_rata_antrean"].max()
    warna_batang = [
        t["chart_peak"] if val == nilai_maks else t["chart_bar"]
        for val in df_jam["rata_rata_antrean"]
    ]

    fig = go.Figure(
        data=[
            go.Bar(
                x=df_jam["jam_label"],
                y=df_jam["rata_rata_antrean"],
                marker_color=warna_batang,
                text=df_jam["rata_rata_antrean"],
                textposition="outside",
                hovertemplate="Jam %{x}<br>Rata-rata: %{y} orang<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        paper_bgcolor=t["panel"],
        plot_bgcolor=t["panel"],
        font=dict(color=t["text"]),
        height=340,
        margin=dict(l=24, r=20, t=24, b=36),
        xaxis=dict(
            title="Jam operasional",
            tickfont=dict(color=t["text"]),
            title_font=dict(color=t["muted"]),
            showgrid=False,
            linecolor=t["border"],
        ),
        yaxis=dict(
            title="Rata-rata orang mengantre",
            tickfont=dict(color=t["text"]),
            title_font=dict(color=t["muted"]),
            gridcolor=t["chart_grid"],
            zerolinecolor=t["border"],
            rangemode="tozero",
        ),
        showlegend=False,
    )
    return fig


def buat_grafik_hari(df_hari, mode: str) -> go.Figure:
    t = THEME_TOKENS[mode]
    fig = go.Figure()
    # Gunakan kombinasi bentuk titik + pola garis putus-putus agar seri tidak dibedakan lewat warna saja.
    fig.add_trace(
        go.Scatter(
            x=df_hari["hari"],
            y=df_hari["puncak_antrean"],
            mode="lines+markers",
            name="Puncak antrean",
            line=dict(color=t["chart_peak"], width=2.5, dash="dash"),
            marker=dict(size=9, symbol="square", color=t["chart_peak"]),
            hovertemplate="%{x}<br>Puncak: %{y} orang<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df_hari["hari"],
            y=df_hari["rata_rata_antrean"],
            mode="lines+markers",
            name="Rata-rata per jam",
            line=dict(color=t["chart_bar"], width=2.5, dash="solid"),
            marker=dict(size=8, symbol="circle", color=t["chart_bar"]),
            hovertemplate="%{x}<br>Rata-rata: %{y} orang<extra></extra>",
        )
    )
    fig.update_layout(
        paper_bgcolor=t["panel"],
        plot_bgcolor=t["panel"],
        font=dict(color=t["text"]),
        height=350,
        margin=dict(l=24, r=20, t=44, b=40),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.03,
            xanchor="left",
            x=0.0,
            font=dict(color=t["text"]),
        ),
        xaxis=dict(
            title="Hari operasional",
            tickfont=dict(color=t["text"]),
            title_font=dict(color=t["muted"]),
            gridcolor=t["chart_grid"],
            linecolor=t["border"],
        ),
        yaxis=dict(
            title="Jumlah orang",
            tickfont=dict(color=t["text"]),
            title_font=dict(color=t["muted"]),
            gridcolor=t["chart_grid"],
            zerolinecolor=t["border"],
            rangemode="tozero",
        ),
    )
    return fig


def halaman_analitik_dan_pengelola(cafes: list[dict], load_error: str | None) -> None:
    st.markdown(
        """
        <div class="qc-page-header">
            <h1>Analitik Jam Sibuk & Operasional Gerai</h1>
            <p>Sesuaikan jumlah kasir aktif serta durasi layanan per pelanggan, lalu tinjau pola kepadatan per jam dan per hari.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if load_error:
        render_notice(load_error, level="err")
        return

    if cafes:
        with st.expander("Panel Operasional Pengelola Gerai (Kasir, Durasi Layanan, & Koreksi Antrean)", expanded=True):
            nama_ke_obj = {c["nama"]: c for c in cafes}
            nama_dipilih = st.selectbox("Pilih gerai yang dikelola", list(nama_ke_obj.keys()), key="manage_cafe")
            cafe_target = nama_ke_obj[nama_dipilih]

            c_kasir, c_layanan, c_antrean = st.columns(3)
            with c_kasir:
                kasir_baru = st.number_input(
                    f"Kasir aktif (maks. {cafe_target['total_kasir']})",
                    min_value=1,
                    max_value=int(cafe_target["total_kasir"]),
                    value=int(cafe_target["kasir_aktif"]),
                )
            with c_layanan:
                layanan_baru = st.number_input(
                    "Waktu layanan (menit/orang)",
                    min_value=0.5,
                    max_value=30.0,
                    value=float(cafe_target["rata_waktu_layanan_menit"]),
                    step=0.5,
                )
            with c_antrean:
                antrean_manual = st.number_input(
                    "Jumlah antrean saat ini (orang)",
                    min_value=0,
                    max_value=100,
                    value=int(cafe_target["jumlah_antrean"]),
                )

            pratinjau_tunggu = hitung_waktu_tunggu(
                int(antrean_manual),
                float(layanan_baru),
                int(kasir_baru),
            )
            st.caption(
                f"Pratinjau waktu tunggu baru untuk {nama_dipilih}: {pratinjau_tunggu} menit "
                f"({int(antrean_manual)} orang dibagi {int(kasir_baru)} kasir aktif)."
            )

            if st.button("Simpan Pengaturan Gerai", type="primary"):
                update_cafe_queue(
                    cafe_id=cafe_target["id"],
                    jumlah_antrean_baru=int(antrean_manual),
                    kasir_aktif_baru=int(kasir_baru),
                    rata_waktu_layanan_baru=float(layanan_baru),
                    sumber_data="pengelola",
                )
                st.session_state["flash_notice"] = (
                    f"Operasional {nama_dipilih} diperbarui: {int(kasir_baru)} kasir aktif, "
                    f"{float(layanan_baru):.1f} mnt/orang, {int(antrean_manual)} orang mengantre."
                )
                st.rerun()

    st.subheader("Pola Keramaian Berdasarkan Riwayat Antrean")

    pilihan_filter = {"Semua Gerai (Rata-rata per Gerai)": "SEMUA"}
    for c in cafes:
        pilihan_filter[c["nama"]] = c["id"]

    label_filter = st.selectbox("Tampilkan riwayat untuk", list(pilihan_filter.keys()))
    df_history, history_err = load_history_df_safe(cafe_id=pilihan_filter[label_filter])

    if history_err:
        render_notice(history_err, level="err")
        return

    if df_history.empty:
        render_notice(
            f"Belum ada catatan riwayat antrean untuk pilihan '{label_filter}'. "
            "Simpan pembaruan dari halaman Deteksi Kamera atau Panel Operasional di atas untuk mulai merekam data.",
            level="warn",
        )
        return

    ringkasan = ringkasan_peak_hour(df_history)
    render_notice(
        f"Menampilkan {ringkasan['jumlah_catatan']} catatan dari data/queue_history.csv "
        "(mencakup baseline simulasi Senin-Jumat pukul 08:00-16:00 serta pembaruan yang Anda simpan)."
    )

    st.markdown(
        f"""
        <div class="qc-summary-strip" aria-label="Ringkasan jam sibuk">
            <div class="qc-summary-cell">
                <div class="qc-summary-label">Jam Tersibuk (Rata-rata {ringkasan["rata_antrean_jam_tersibuk"]} org)</div>
                <div class="qc-summary-val">{html.escape(str(ringkasan["jam_tersibuk"]))}</div>
            </div>
            <div class="qc-summary-cell">
                <div class="qc-summary-label">Jam Paling Lengang</div>
                <div class="qc-summary-val">{html.escape(str(ringkasan["jam_terlengang"]))}</div>
            </div>
            <div class="qc-summary-cell">
                <div class="qc-summary-label">Hari Terpadat</div>
                <div class="qc-summary-val">{html.escape(str(ringkasan["hari_terpadat"]))}</div>
            </div>
            <div class="qc-summary-cell">
                <div class="qc-summary-label">Rata-rata Antrean per Jam</div>
                <div class="qc-summary-val">{ringkasan["rata_antrean_keseluruhan"]} org</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    mode = st.session_state["theme_mode"]
    col_chart1, col_chart2 = st.columns(2)
    with col_chart1:
        st.markdown(
            '<div class="qc-chart-heading">Jam berapa antrean paling lengang dan paling padat?</div>',
            unsafe_allow_html=True,
        )
        df_jam = agregasi_antrean_per_jam(df_history)
        st.plotly_chart(
            buat_grafik_jam(df_jam, mode),
            use_container_width=True,
            config={"displayModeBar": False},
        )

    with col_chart2:
        st.markdown(
            '<div class="qc-chart-heading">Hari apa beban antrean rata-rata dan puncak tertinggi terjadi?</div>',
            unsafe_allow_html=True,
        )
        df_hari = agregasi_antrean_per_hari(df_history)
        st.plotly_chart(
            buat_grafik_hari(df_hari, mode),
            use_container_width=True,
            config={"displayModeBar": False},
        )


def main() -> None:
    init_session_state()
    inject_transit_styles(st.session_state["theme_mode"])

    cafes, load_error = load_cafes_safe()
    halaman = render_sidebar(cafes)

    pesan_kilat = pop_flash_notice()
    if pesan_kilat:
        render_notice(pesan_kilat, level="ok")

    if halaman == "Papan Antrean & Rekomendasi":
        halaman_papan_antrean(cafes, load_error)
    elif halaman == "Deteksi Kamera & Simulasi ROI":
        halaman_deteksi_kamera(cafes, load_error)
    else:
        halaman_analitik_dan_pengelola(cafes, load_error)


if __name__ == "__main__":
    main()
