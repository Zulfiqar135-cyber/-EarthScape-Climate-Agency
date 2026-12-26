import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import IsolationForest

import time
import requests
from datetime import datetime, timedelta
import os
import sys
import hashlib
import secrets
try:
    import bcrypt
except ImportError:
    bcrypt = None
try:
   from integrations import integration_status, check_live_endpoint, check_mongodb
except (ImportError, AttributeError):
   import integrations as _integrations

   def integration_status():
       return getattr(
           _integrations,
           "integration_status",
           lambda: {},
       )()

   def check_live_endpoint(name):
       checker = getattr(_integrations, "check_live_endpoint", None)
       if checker is not None:
           return checker(name)
       return {"configured": False, "live": False, "detail": "Integration module is stale; restart Streamlit"}
   def check_mongodb():
       checker = getattr(_integrations, "check_mongodb", None)
       if checker is not None:
           return checker()
       return {"configured": False, "live": False, "detail": "Integration module is stale; restart Streamlit"}
from persistence import LocalStore, MongoStore

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
GLOBE_IMAGE_PATH = os.path.join(PROJECT_DIR, "assets", "earthscape-globe.png")
GLOBE_IMAGE_AVAILABLE = os.path.isfile(GLOBE_IMAGE_PATH)
mongo_uri = os.getenv("MONGODB_URI", "").strip()
if mongo_uri:
    try:
        STORE = MongoStore(uri=mongo_uri)
        STORE.initialize()
    except Exception as mongo_error:
        os.environ["EARTHSCAPE_MONGO_ERROR"] = str(mongo_error)
        STORE = LocalStore(PROJECT_DIR)
else:
    STORE = LocalStore(PROJECT_DIR)
STORE.initialize()

st.set_page_config(
    page_title="EarthScape Climate Agency | Big Data Portal",
    page_icon=GLOBE_IMAGE_PATH if GLOBE_IMAGE_AVAILABLE else "🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    :root {
        --earthscape-bg: #070D1A;
        --earthscape-panel: #101C31;
        --earthscape-accent: #72A7FF;
        --earthscape-cyan: #52E5FF;
        --earthscape-live: #50F2B3;
        --earthscape-teal: #26D3B5;
        --earthscape-violet: #8A7FFF;
        --earthscape-watch: #FFB547;
        --earthscape-critical: #F72585;
    }
    .stApp {
        background:
            radial-gradient(circle at 12% 18%, rgba(82,229,255,.13), transparent 26rem),
            radial-gradient(circle at 88% 72%, rgba(38,211,181,.10), transparent 28rem),
            radial-gradient(circle at 70% 8%, rgba(138,127,255,.08), transparent 22rem),
            var(--earthscape-bg);
    }
    .main-header {
        position: relative;
        overflow: hidden;
        background: linear-gradient(115deg, rgba(11,19,43,.92), rgba(28,37,65,.88), rgba(0,109,119,.72));
        padding: 1.5rem 1.75rem;
        border: 1px solid rgba(255,255,255,.14);
        border-radius: 18px;
        border-left: 6px solid var(--earthscape-accent);
        margin-bottom: 1.5rem;
        box-shadow: 0 16px 45px rgba(0,229,160,.13), inset 0 1px rgba(255,255,255,.12);
        backdrop-filter: blur(18px);
    }
    .main-header::after {
        content: "";
        position: absolute;
        inset: -100% -30%;
        background: linear-gradient(115deg, transparent 42%, rgba(255,255,255,.16) 50%, transparent 58%);
        transform: translateX(-35%);
        animation: crystal-shimmer 7s ease-in-out infinite;
        pointer-events: none;
    }
    [data-testid="stMetric"], [data-testid="stForm"], [data-testid="stExpander"], [data-testid="stDataFrame"] {
        transition: transform .25s ease, box-shadow .25s ease, border-color .25s ease;
    }
    [data-testid="stMetric"]:hover, [data-testid="stExpander"]:hover {
        transform: translateY(-4px) scale(1.008);
        box-shadow: 0 18px 42px rgba(82,229,255,.13), inset 0 1px rgba(255,255,255,.14);
    }
    [data-testid="stExpander"] { border-radius: 14px; overflow: hidden; }
    .stButton>button {
        position: relative;
        overflow: hidden;
        border: 1px solid rgba(82,229,255,.30);
        border-radius: 10px;
        font-weight: 650;
        background: linear-gradient(120deg, rgba(28,37,65,.92), rgba(0,109,119,.58));
        box-shadow: 0 8px 24px rgba(0,0,0,.18), inset 0 1px rgba(255,255,255,.10);
        transition: transform .22s ease, box-shadow .22s ease, border-color .22s ease;
    }
    .stButton>button::after {
        content: "";
        position: absolute;
        width: 34px; height: 160%;
        left: -70px; top: -30%;
        transform: rotate(18deg);
        background: rgba(255,255,255,.22);
        filter: blur(3px);
        transition: left .55s ease;
    }
    .stButton>button:hover {
        transform: translateY(-3px);
        border-color: var(--earthscape-accent);
        box-shadow: 0 14px 34px rgba(91,141,255,.28), 0 0 18px rgba(82,229,255,.18);
    }
    .stButton>button:hover::after { left: calc(100% + 30px); }
    .stButton>button:active { transform: translateY(0) scale(.98); }
    [data-testid="stSidebar"] {
        border-right: 1px solid rgba(82,229,255,.16);
        background: linear-gradient(180deg, rgba(11,19,43,.96), rgba(28,37,65,.92));
        backdrop-filter: blur(18px);
    }
    [data-testid="stSidebar"] [role="radiogroup"] label {
        border-radius: 10px;
        transition: background .2s ease, transform .2s ease, color .2s ease;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:hover {
        background: rgba(82,229,255,.10);
        transform: translateX(4px);
    }
    .earthscape-cursor {
        position: fixed;
        left: var(--earthscape-x, 50vw);
        top: var(--earthscape-y, 50vh);
        width: 300px; height: 300px;
        transform: translate(-50%, -50%);
        border-radius: 50%;
        background: radial-gradient(circle, rgba(82,229,255,.10), rgba(0,229,160,.035) 32%, transparent 68%);
        filter: blur(4px);
        pointer-events: none;
        z-index: 9999;
    }
    .earthscape-crystals {
        position: fixed; inset: 0;
        overflow: hidden;
        pointer-events: none;
        z-index: 0;
        opacity: .38;
    }
    .earthscape-crystals i {
        position: absolute;
        width: 16px; height: 16px;
        background: linear-gradient(135deg, rgba(255,255,255,.85), rgba(82,229,255,.18));
        clip-path: polygon(50% 0, 100% 35%, 78% 100%, 22% 100%, 0 35%);
        filter: drop-shadow(0 0 8px rgba(82,229,255,.8));
        animation: crystal-float var(--duration, 12s) ease-in-out infinite alternate;
    }
    .earthscape-crystals i:nth-child(3n) { width: 9px; height: 9px; }
    .earthscape-crystals i:nth-child(1) { left: 8%; top: 18%; --duration: 9s; }
    .earthscape-crystals i:nth-child(2) { left: 24%; top: 78%; --duration: 14s; }
    .earthscape-crystals i:nth-child(3) { left: 42%; top: 12%; --duration: 11s; }
    .earthscape-crystals i:nth-child(4) { left: 67%; top: 24%; --duration: 16s; }
    .earthscape-crystals i:nth-child(5) { left: 86%; top: 15%; --duration: 10s; }
    .earthscape-crystals i:nth-child(6) { left: 92%; top: 68%; --duration: 13s; }
    .earthscape-crystals i:nth-child(7) { left: 72%; top: 88%; --duration: 18s; }
    .earthscape-crystals i:nth-child(8) { left: 15%; top: 58%; --duration: 15s; }
    @keyframes crystal-float {
        to { transform: translate3d(24px,-38px,0) rotate(120deg) scale(.72); opacity:.18; }
    }
    @keyframes crystal-shimmer {
        0%,25% { transform: translateX(-55%); }
        65%,100% { transform: translateX(55%); }
    }
    .earthscape-login-header {
        background: linear-gradient(115deg, rgba(11,19,43,.92), rgba(28,37,65,.88), rgba(0,109,119,.72)) !important;
        border: 1px solid rgba(255,255,255,.14) !important;
        border-left: 6px solid #72A7FF !important;
        border-radius: 18px !important;
        padding: 1.5rem 1.75rem !important;
        margin-bottom: 1.5rem !important;
        box-shadow: 0 16px 45px rgba(91,141,255,.18), inset 0 1px rgba(255,255,255,.12) !important;
    }
    .earthscape-login-header h1 {
        margin: 0 0 .45rem 0;
        font-size: 2.15rem;
        letter-spacing: -.035em;
    }
    .earthscape-login-header p {
        margin: 0;
        color: #52E5FF;
        font-size: 1.05rem;
    }
    .st-key-login_form {
        background: rgba(11,19,43,.78) !important;
        border: 1px solid rgba(255,255,255,.14) !important;
        border-radius: 14px !important;
        padding: 1.15rem 1.15rem 1.25rem !important;
        box-shadow: none !important;
    }
    .stApp::before {
        content: "";
        position: fixed;
        inset: 0;
        pointer-events: none;
        background:
            radial-gradient(circle at 78% 12%, rgba(91,141,255,.10), transparent 22rem),
            radial-gradient(circle at 18% 82%, rgba(38,211,181,.08), transparent 24rem);
    }
    [data-testid="stSidebar"] {
        background:
            linear-gradient(180deg, rgba(8,17,33,.98), rgba(11,27,48,.96)),
            radial-gradient(circle at top, rgba(82,229,255,.12), transparent 18rem) !important;
        border-right: 1px solid rgba(82,229,255,.22) !important;
        box-shadow: 18px 0 60px rgba(0,0,0,.22);
    }
    [data-testid="stSidebar"] .st-key-sidebar_profile {
        background:
            linear-gradient(135deg, rgba(91,141,255,.16), rgba(38,211,181,.10)),
            rgba(12,25,45,.92) !important;
        border: 1px solid rgba(119,173,255,.28) !important;
        border-top: 2px solid #6ba6ff !important;
        border-radius: 16px !important;
        box-shadow: 0 16px 45px rgba(0,0,0,.24), inset 0 1px rgba(255,255,255,.08);
    }
    [data-testid="stSidebar"] [role="radiogroup"] label {
        margin: .14rem 0;
        border: 1px solid transparent;
        border-radius: 11px;
        padding: .38rem .55rem;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:has([aria-checked="true"]) {
        background: linear-gradient(90deg, rgba(91,141,255,.26), rgba(38,211,181,.13));
        border-color: rgba(107,166,255,.38);
        box-shadow: inset 3px 0 #72a7ff, 0 8px 24px rgba(0,0,0,.18);
    }
    .main-header {
        background:
            radial-gradient(circle at 92% 5%, rgba(91,141,255,.24), transparent 15rem),
            linear-gradient(115deg, rgba(10,21,40,.96), rgba(17,37,64,.92)) !important;
        border: 1px solid rgba(119,173,255,.22) !important;
        border-left: 4px solid #72a7ff !important;
        border-radius: 20px !important;
        box-shadow: 0 24px 70px rgba(0,0,0,.28), inset 0 1px rgba(255,255,255,.08) !important;
    }
    [data-testid="stMetric"] {
        background:
            linear-gradient(145deg, rgba(20,43,75,.94), rgba(11,28,50,.96));
        border: 1px solid rgba(119,173,255,.20);
        border-radius: 16px;
        box-shadow: 0 16px 38px rgba(0,0,0,.22), inset 0 1px rgba(255,255,255,.06);
    }
    .st-key-earthscape_command_header {
        background:
            radial-gradient(circle at 88% 45%, rgba(82,229,255,.16), transparent 10rem),
            linear-gradient(115deg, rgba(8,18,38,.96), rgba(15,35,65,.94)) !important;
        border: 1px solid rgba(137,180,255,.30) !important;
        border-left: 4px solid #72A7FF !important;
        border-radius: 22px !important;
        padding: 1.15rem 1.5rem !important;
        margin-bottom: 1.1rem;
        box-shadow: 0 24px 70px rgba(0,0,0,.34), inset 0 1px rgba(255,255,255,.10);
    }
    .st-key-earthscape_command_header [data-testid="stMarkdownContainer"] p {
        margin-bottom: 0;
    }
    .earthscape-header-icon {
        display: grid;
        place-items: center;
        width: 58px;
        height: 58px;
        border: 1px solid rgba(82,229,255,.34);
        border-radius: 18px;
        background: rgba(82,229,255,.10);
        color: #52E5FF;
        font-size: 2.1rem;
        box-shadow: 0 0 30px rgba(82,229,255,.12);
    }
    .st-key-earthscape_header_icon {
        display: grid;
        place-items: center;
        width: 72px;
        height: 72px;
        flex: 0 0 72px;
        border: 1px solid rgba(82,229,255,.34);
        border-radius: 20px;
        background: rgba(82,229,255,.12);
        color: #52E5FF;
        box-shadow: 0 0 34px rgba(82,229,255,.16), inset 0 1px rgba(255,255,255,.16);
        overflow: hidden;
    }
    .st-key-earthscape_header_icon [data-testid="stMarkdownContainer"] {
        display: grid;
        place-items: center;
        font-size: 2.1rem;
    }
    .st-key-earthscape_header_icon img {
        width: 68px !important;
        height: 68px !important;
        object-fit: contain;
        border-radius: 18px;
    }
    .st-key-earthscape_command_header {
        overflow: hidden;
    }
    .earthscape-header-copy {
        min-width: 0;
        overflow-wrap: anywhere;
    }
    .earthscape-header-copy h2,
    .earthscape-header-copy p {
        max-width: 100%;
    }
    @media (max-width: 760px) {
        .st-key-earthscape_command_header {
            flex-wrap: wrap !important;
        }
        .st-key-earthscape_header_icon {
            width: 64px;
            height: 64px;
            flex-basis: 64px;
        }
        .st-key-earthscape_header_icon img {
            width: 60px !important;
            height: 60px !important;
        }
    }
    .earthscape-header-copy h2 {
        margin: 0 0 .12rem;
        font-size: 1.72rem;
        letter-spacing: -.035em;
    }
    .earthscape-header-copy .eyebrow {
        color: #79d8cc;
        font-size: .68rem;
        letter-spacing: .22em;
        text-transform: uppercase;
    }
    .earthscape-header-copy p {
        color: #A8BBD4;
        margin: 0;
    }
    .earthscape-theme-aurora .stApp {
        background:
            radial-gradient(circle at 12% 14%, rgba(82,229,255,.18), transparent 28rem),
            radial-gradient(circle at 88% 78%, rgba(151,117,250,.14), transparent 30rem),
            #091326 !important;
    }
    .earthscape-theme-midnight .stApp {
        background:
            radial-gradient(circle at 12% 18%, rgba(82,229,255,.09), transparent 26rem),
            radial-gradient(circle at 88% 72%, rgba(72,85,166,.10), transparent 28rem),
            #060C18 !important;
    }
    .st-key-dashboard_stations [data-baseweb="button"],
    .st-key-dashboard_stations button {
        border: 1px solid rgba(82,229,255,.38) !important;
        border-radius: 999px !important;
        background: linear-gradient(135deg, rgba(16,43,70,.92), rgba(13,31,58,.92)) !important;
        color: #7fe7ff !important;
        box-shadow: 0 8px 24px rgba(0,0,0,.18), inset 0 1px rgba(255,255,255,.08);
    }
    .st-key-dashboard_stations [aria-pressed="true"],
    .st-key-dashboard_stations [aria-selected="true"] {
        background: linear-gradient(135deg, #526eff, #18b9ce) !important;
        color: white !important;
        border-color: rgba(160,196,255,.75) !important;
        box-shadow: 0 0 24px rgba(82,229,255,.24), inset 0 1px rgba(255,255,255,.24);
    }
    .earthscape-orbital-header {
        position: relative;
        min-height: 118px;
        overflow: hidden;
        border: 1px solid rgba(137,180,255,.30);
        border-radius: 22px;
        padding: 1.2rem 1.55rem;
        margin-bottom: 1.1rem;
        background:
            radial-gradient(circle at 86% 50%, rgba(82,229,255,.18), transparent 9rem),
            linear-gradient(115deg, rgba(8,18,38,.96), rgba(15,35,65,.94));
        box-shadow: 0 24px 70px rgba(0,0,0,.34), inset 0 1px rgba(255,255,255,.10);
    }
    .earthscape-orbital-header:after {
        content: "";
        position: absolute;
        width: 180px;
        height: 180px;
        right: 3.5%;
        top: -70%;
        border: 1px solid rgba(82,229,255,.34);
        border-radius: 50%;
        box-shadow: 0 0 0 28px rgba(82,229,255,.025), 0 0 0 58px rgba(82,229,255,.018);
        animation: earthscape-orbit 14s linear infinite;
    }
    .earthscape-orbital-header .eyebrow {
        color: #79d8cc;
        font-size: .68rem;
        letter-spacing: .22em;
        text-transform: uppercase;
    }
    .earthscape-orbital-header h2 {
        margin: .28rem 0 .12rem;
        font-size: 1.72rem;
        letter-spacing: -.035em;
    }
    .earthscape-orbital-header p {
        margin: 0;
        color: #A8BBD4;
    }
    @keyframes earthscape-orbit {
        to { transform: rotate(360deg); }
    }
    .earthscape-pulse {
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: .55rem;
        margin: .25rem 0 1rem;
    }
    .earthscape-pulse span {
        border: 1px solid rgba(119,173,255,.20);
        border-radius: 12px;
        padding: .52rem .68rem;
        background: rgba(13,29,51,.78);
        color: #AFC2DE;
        font-size: .78rem;
    }
    .earthscape-pulse b {
        color: #75E6FF;
        font-weight: 700;
    }
    .earthscape-command-strip {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: .55rem;
        margin: 0 0 1rem;
    }
    .earthscape-command-strip span {
        min-height: 3.1rem;
        display: flex;
        align-items: center;
        gap: .55rem;
        border: 1px solid rgba(137,180,255,.16);
        border-radius: 14px;
        padding: .58rem .72rem;
        background: linear-gradient(135deg, rgba(15,35,65,.86), rgba(11,19,43,.72));
        color: #C5D5EA;
        font-size: .78rem;
    }
    .earthscape-command-strip i {
        width: .48rem;
        height: .48rem;
        border-radius: 50%;
        background: #52E5FF;
        box-shadow: 0 0 12px rgba(82,229,255,.85);
    }
    .earthscape-command-strip strong {
        color: #75E6FF;
    }
    .earthscape-live-dot {
        display: inline-block;
        width: .48rem;
        height: .48rem;
        margin-right: .42rem;
        border-radius: 50%;
        background: #50F2B3;
        box-shadow: 0 0 0 0 rgba(80,242,179,.55);
        animation: earthscape-live-pulse 1.8s ease-out infinite;
    }
    .earthscape-status-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: .65rem;
        margin: 0 0 1rem;
    }
    .earthscape-status-card {
        min-height: 88px;
        border: 1px solid rgba(137,180,255,.18);
        border-radius: 15px;
        padding: .72rem .82rem;
        background: linear-gradient(145deg, rgba(18,39,70,.92), rgba(11,19,43,.82));
        box-shadow: inset 0 1px rgba(255,255,255,.06);
        transition: transform .22s ease, border-color .22s ease, box-shadow .22s ease;
    }
    .earthscape-status-card:hover {
        transform: translateY(-3px);
        border-color: rgba(82,229,255,.38);
        box-shadow: 0 14px 34px rgba(34,132,255,.12);
    }
    .earthscape-status-card small {
        color: #90A8C6;
        letter-spacing: .10em;
        text-transform: uppercase;
    }
    .earthscape-status-card strong {
        display: block;
        margin-top: .25rem;
        color: #F0F4F8;
        font-size: 1.18rem;
    }
    .earthscape-status-card span {
        color: var(--earthscape-live);
        font-size: .76rem;
    }
    .earthscape-palette-legend {
        display: flex;
        flex-wrap: wrap;
        gap: .42rem;
        margin: -.35rem 0 1rem;
    }
    .earthscape-palette-legend span {
        border: 1px solid rgba(255,255,255,.10);
        border-radius: 999px;
        padding: .28rem .58rem;
        background: rgba(16,28,49,.82);
        color: #C5D5EA;
        font-size: .68rem;
    }
    .earthscape-palette-legend i {
        display: inline-block;
        width: .48rem;
        height: .48rem;
        margin-right: .32rem;
        border-radius: 50%;
        vertical-align: 0;
    }
    .earthscape-palette-legend .live { background: #50F2B3; box-shadow: 0 0 8px rgba(80,242,179,.7); }
    .earthscape-palette-legend .watch { background: #FFB547; box-shadow: 0 0 8px rgba(255,181,71,.55); }
    .earthscape-palette-legend .critical { background: #F72585; box-shadow: 0 0 8px rgba(247,37,133,.65); }
    .earthscape-palette-legend .context { background: #8A7FFF; box-shadow: 0 0 8px rgba(138,127,255,.55); }
    @keyframes earthscape-live-pulse {
        70% { box-shadow: 0 0 0 7px rgba(80,242,179,0); }
        100% { box-shadow: 0 0 0 0 rgba(80,242,179,0); }
    }
    .st-key-readme-empty-card {
        background: rgba(9, 17, 36, .82);
        border: 1px solid rgba(137,180,255,.26);
        border-left: 3px solid #72A7FF;
        border-radius: 4px;
        padding: .85rem 1.1rem 1.8rem;
        margin-top: .35rem;
    }
    .earthscape-readme-heading {
        display: flex;
        align-items: center;
        gap: .52rem;
        border-bottom: 1px solid rgba(137,180,255,.30);
        padding: 0 0 .72rem;
        color: #F0F4F8;
        text-transform: uppercase;
        letter-spacing: .08em;
        font-size: .86rem;
    }
    .earthscape-readme-heading-icon {
        color: #72A7FF;
        font-size: 1.12rem;
    }
    .earthscape-readme-empty {
        text-align: center;
        padding: 2.1rem 1rem .45rem;
    }
    .earthscape-readme-book {
        color: #C7D8F2;
        font-family: Georgia, serif;
        font-size: 2rem;
        line-height: 1;
        margin-bottom: .65rem;
    }
    .earthscape-readme-empty h3 {
        color: #72A7FF;
        margin: 0 0 .28rem;
        font-size: 1.05rem;
    }
    .earthscape-readme-empty p {
        color: #AAB8CF;
        margin: 0;
        font-size: .92rem;
    }
    @media (max-width: 900px) {
        .earthscape-pulse { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .earthscape-command-strip { grid-template-columns: 1fr; }
        .earthscape-status-grid { grid-template-columns: 1fr; }
    }
    @media (prefers-reduced-motion: reduce) {
        * { animation-duration: .001ms !important; animation-iteration-count: 1 !important; transition-duration: .001ms !important; }
        .earthscape-orbital-header:after { animation: none !important; }
        .earthscape-live-dot { animation: none !important; }
    }
</style>
""", unsafe_allow_html=True)

def hash_password(password):
    if bcrypt is not None:
        return "bcrypt:" + bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000).hex()
    return f"pbkdf2_sha256:{salt}:{digest}"


def verify_password(password, password_hash):
    if password_hash.startswith("bcrypt:"):
        if bcrypt is None:
            return False
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.removeprefix("bcrypt:").encode("utf-8"))
    if password_hash.startswith("pbkdf2_sha256:"):
        _, salt, expected = password_hash.split(":", 2)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000).hex()
        return secrets.compare_digest(actual, expected)
    return False


def local_super_agent(prompt, climate_df):
    text = prompt.lower()
    if any(word in text for word in ("summary", "overview", "dataset", "data")):
        if climate_df.empty:
            return "The active climate dataset is empty."
        numeric = climate_df.select_dtypes(include="number")
        averages = numeric.mean().round(2).to_dict()
        return (
            f"The active dataset contains **{len(climate_df):,} records** across "
            f"**{climate_df['Station'].nunique()} stations**. "
            f"Average values: {', '.join(f'{key}: {value}' for key, value in averages.items())}."
        )
    if "anomal" in text:
        if {"Temperature_C", "CO2_ppm"}.issubset(climate_df.columns):
            model = IsolationForest(contamination=0.05, random_state=42)
            labels = model.fit_predict(climate_df[["Temperature_C", "CO2_ppm"]].dropna())
            count = int((labels == -1).sum())
            return f"The local Isolation Forest scan flags **{count} potential anomalies** (approximately 5% sensitivity)."
    if "forecast" in text or "predict" in text:
        return "Open **ML Predictive & Anomaly Models**, select a station, and choose a forecast horizon. The current local model is Linear Regression for temperature trend projection."
    if "alert" in text:
        return f"There are **{len(st.session_state.alerts_log)}** alerts in the current incident log."
    if "ticket" in text or "support" in text:
        return f"There are **{len(st.session_state.tickets)}** support tickets in the current session/store."
    if "mongo" in text:
        result = check_mongodb()
        return f"MongoDB status: {'live' if result['live'] else 'unavailable'} — {result['detail']}."
    if "hdfs" in text or "hadoop" in text or "yarn" in text:
        statuses = integration_status()
        hdfs = "configured" if statuses["HDFS (WebHDFS)"]["configured"] else "not configured"
        yarn = "configured" if statuses["Hadoop YARN"]["configured"] else "not configured"
        return f"HDFS is {hdfs}; YARN is {yarn}. Live jobs require valid cluster endpoints and credentials."
    if "kafka" in text or "stream" in text:
        status = integration_status()["Kafka"]["configured"]
        return "Kafka is configured" if status else "Kafka is not configured (KAFKA_BOOTSTRAP_SERVERS is missing)."
    if "upload" in text or "ingest" in text:
        return "Use **HDFS Data Ingestion & Storage**. CSV/JSON uploads require Date and Station; climate records should include Temperature_C and CO2_ppm."
    if any(word in text for word in ("help", "what can", "modules", "handle")):
        return (
            "I can inspect the active climate dataset, explain anomalies and forecasts, report alerts/tickets, "
            "summarize integration status, and guide you through every portal module. "
            "Ask, for example: 'summarize data', 'find anomalies', 'forecast temperature', 'MongoDB status', or 'how do I upload data?'"
        )
    return (
        "I can handle climate data summaries, anomaly checks, forecast guidance, alerts, tickets, uploads, "
        "and integration status. Rephrase your request using one of those topics."
    )


def llm_super_agent(prompt, climate_df, provider="OpenAI", model=None):
    provider_configs = {
        "OpenAI": ("OPENAI", "openai", "https://api.openai.com/v1/chat/completions", "gpt-4o-mini"),
        "DeepSeek": ("DEEPSEEK", "deepseek", "https://api.deepseek.com/chat/completions", "deepseek-chat"),
        "OpenRouter": ("OPENROUTER", "openrouter", "https://openrouter.ai/api/v1/chat/completions", "openai/gpt-4o-mini"),
        "Groq": ("GROQ", "groq", "https://api.groq.com/openai/v1/chat/completions", "llama-3.3-70b-versatile"),
        "Google Gemini": ("GOOGLE", "google", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "gemini-2.5-flash"),
    }
    if provider == "All":
        for candidate in provider_configs:
            env_prefix, secret_prefix, _, _ = provider_configs[candidate]
            api_key = os.getenv(f"{env_prefix}_API_KEY", "").strip()
            if not api_key:
                try:
                    api_key = str(st.secrets[f"{secret_prefix}_api_key"]).strip()
                except Exception:
                    api_key = ""
            if not api_key:
                continue
            result = llm_super_agent(prompt, climate_df, candidate)
            if result and not str(result).startswith("LLM "):
                return result
        return None
    if provider not in provider_configs:
        return "The selected provider is not supported yet. Use OpenAI, DeepSeek, OpenRouter, Groq, or Google Gemini."

    env_prefix, secret_prefix, default_url, default_model = provider_configs[provider]
    api_key = os.getenv(f"{env_prefix}_API_KEY", "").strip()
    if not api_key:
        try:
            api_key = str(st.secrets[f"{secret_prefix}_api_key"]).strip()
        except Exception:
            api_key = ""
    if not api_key:
        return None

    api_url = os.getenv(f"{env_prefix}_API_URL", "").strip()
    if not api_url:
        try:
            api_url = str(st.secrets[f"{secret_prefix}_api_url"]).strip()
        except Exception:
            api_url = default_url
    configured_model = os.getenv(f"{env_prefix}_MODEL", "").strip()
    if not configured_model:
        try:
            configured_model = str(st.secrets[f"{secret_prefix}_model"]).strip()
        except Exception:
            configured_model = default_model
    model = model or configured_model or default_model
    dataset_context = "Dataset unavailable."
    if not climate_df.empty:
        dataset_context = (
            f"{len(climate_df)} records, "
            f"{climate_df['Station'].nunique()} stations, "
            f"columns {', '.join(map(str, climate_df.columns))}"
        )
    try:
        response = requests.post(
            api_url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are EarthScape Super Agent. Help operate a climate/Hadoop portal. "
                            "Be concise and honest. Never claim that HDFS, YARN, Kafka, or MongoDB is live "
                            "unless current integration status confirms it."
                    ),
                    },
                    {"role": "user", "content": f"Portal context: {dataset_context}\n\nUser request: {prompt}"},
                ],
                "temperature": 0.2,
            },
            timeout=30,
        )
        if not response.ok:
            try:
                provider_message = response.json()
                error = provider_message.get("error", provider_message)
                if isinstance(error, dict):
                    error = error.get("message") or error.get("code") or str(error)
            except Exception:
                error = response.text[:300]
            if response.status_code == 401:
                return (
                    "LLM authentication failed (401 Unauthorized). "
                    "The configured key is not accepted by the selected API URL/provider. "
                    "Check that the key is valid for this provider and that OPENAI_API_URL points "
                    "to that provider's OpenAI-compatible chat-completions endpoint."
                    + (f" Provider response: {error}" if error else "")
                )
            if response.status_code == 403:
                return f"LLM access denied (403 Forbidden): {error}"
            if response.status_code == 404:
                return f"LLM endpoint or model not found (404): {error}"
            return f"LLM request failed ({response.status_code}): {error}"
        payload = response.json()
        return payload["choices"][0]["message"]["content"]
    except Exception as error:
        return f"LLM request failed: {error}"

@st.cache_resource
def build_users():
    return {
        "admin": {
            "password": hash_password(os.getenv("EARTHSCAPE_ADMIN_PASSWORD", "admin123")),
            "role": "Administrator",
            "name": os.getenv("EARTHSCAPE_ADMIN_NAME", "Dr. Ayesha Khan (Lead Admin)"),
        },
        "analyst": {
            "password": hash_password(os.getenv("EARTHSCAPE_ANALYST_PASSWORD", "analyst123")),
            "role": "Climate Analyst",
            "name": os.getenv("EARTHSCAPE_ANALYST_NAME", "Tariq Mahmood (Data Scientist)"),
        },
        "viewer": {
            "password": hash_password(os.getenv("EARTHSCAPE_VIEWER_PASSWORD", "viewer123")),
            "role": "Stakeholder",
            "name": os.getenv("EARTHSCAPE_VIEWER_NAME", "UN Climate Observer"),
        },
    }


USERS_DB = build_users()

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
    st.session_state.user_role = None
    st.session_state.user_name = None
if "login_failed_attempts" not in st.session_state:
    st.session_state.login_failed_attempts = 0
if "login_lock_until" not in st.session_state:
    st.session_state.login_lock_until = None

if "alerts_log" not in st.session_state:
    stored_alerts = STORE.load_alerts()
    st.session_state.alerts_log = stored_alerts or [
        {"Time": "2026-12-11 08:15:00", "Station": "Arctic-Node-04", "Metric": "CO2 Level", "Value": "438 ppm", "Severity": "HIGH"},
        {"Time": "2026-12-11 14:40:00", "Station": "SouthAsia-Hub-01", "Metric": "Surface Temp", "Value": "41.8 °C", "Severity": "CRITICAL"}
    ]
    if not stored_alerts:
        for alert in st.session_state.alerts_log:
            STORE.save_alert(alert)

if "tickets" not in st.session_state:
    st.session_state.tickets = STORE.load_tickets()

@st.cache_data(ttl="1h")
def generate_climate_data(rows=600):
    np.random.seed(42)
    dates = pd.date_range(end=datetime.today(), periods=rows, freq="D")
    stations = ["Arctic-Node-04", "Amazon-Sensor-02", "SouthAsia-Hub-01", "Pacific-Buoy-09", "Sahara-Grid-07"]
    
    data = []
    for i, date in enumerate(dates):
        station = np.random.choice(stations)
        trend = i * 0.008
        base_temp = {"Arctic-Node-04": -12, "Amazon-Sensor-02": 28, "SouthAsia-Hub-01": 31, "Pacific-Buoy-09": 22, "Sahara-Grid-07": 36}[station]
        temp = round(base_temp + trend + np.random.normal(0, 2.5), 2)
        co2 = round(415 + (i * 0.04) + np.random.normal(0, 4.0), 2)
        humidity = round(np.clip(np.random.normal(62, 15), 10, 99), 1)
        wind_speed = round(np.abs(np.random.normal(18, 7)), 1)
        
        if i % 75 == 0:
            temp += 9.5
            co2 += 25.0
            
        data.append([date, station, temp, co2, humidity, wind_speed])
        
    df = pd.DataFrame(data, columns=["Date", "Station", "Temperature_C", "CO2_ppm", "Humidity_Pct", "Wind_kmh"])
    return df

if "climate_df" not in st.session_state:
    sample_data_path = os.path.join(PROJECT_DIR, "data", "climate_sample.csv")
    df_init = STORE.load_climate()
    if df_init.empty and os.path.exists(sample_data_path):
        df_init = pd.read_csv(sample_data_path)
        df_init["Date"] = pd.to_datetime(df_init["Date"])
    if df_init.empty:
        os.makedirs(os.path.dirname(sample_data_path), exist_ok=True)
        df_init = generate_climate_data(600)
        df_init.to_csv(sample_data_path, index=False)
    if STORE.load_climate().empty:
        STORE.save_climate(df_init)
    st.session_state.climate_df = df_init

for alert in st.session_state.get("alerts_log", []):
    alert.setdefault("Status", "Open")

STATION_LOCATIONS = {
    "Arctic-Node-04": {"lat": 78.22, "lon": 15.65, "region": "Arctic"},
    "Amazon-Sensor-02": {"lat": -3.12, "lon": -60.02, "region": "Amazon Basin"},
    "SouthAsia-Hub-01": {"lat": 28.61, "lon": 77.21, "region": "South Asia"},
    "Pacific-Buoy-09": {"lat": 9.08, "lon": -140.25, "region": "Pacific Ocean"},
    "Sahara-Grid-07": {"lat": 23.42, "lon": 12.80, "region": "Sahara"},
}

def login_page():
    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        st.markdown("""
        <div class="main-header earthscape-login-header" style="text-align:center;">
            <h1>🌍 EarthScape Climate Agency</h1>
            <p>Big Data Climate Intelligence &amp; Hadoop Analytics Portal</p>
        </div>
        """, unsafe_allow_html=True)
        
        with st.form("login_form"):
            st.subheader("🔐 Secure Role-Based Authentication")
            username = st.text_input("Username", placeholder="Enter admin, analyst, or viewer", autocomplete="username")
            password = st.text_input("Password", type="password", placeholder="Enter password", autocomplete="current-password")
            submitted = st.form_submit_button("Access Climate Portal 🚀", width="stretch")
            
            if submitted:
                now = datetime.now()
                if st.session_state.login_lock_until and now < st.session_state.login_lock_until:
                    remaining = int((st.session_state.login_lock_until - now).total_seconds())
                    st.warning(f"Too many failed attempts. Try again in about {remaining} seconds.")
                    return
                if username in USERS_DB and verify_password(password, USERS_DB[username]["password"]):
                    st.session_state.authenticated = True
                    st.session_state.user_role = USERS_DB[username]["role"]
                    st.session_state.user_name = USERS_DB[username]["name"]
                    st.session_state.login_failed_attempts = 0
                    st.session_state.login_lock_until = None
                    st.rerun()
                else:
                    st.session_state.login_failed_attempts += 1
                    if st.session_state.login_failed_attempts >= 5:
                        st.session_state.login_lock_until = datetime.now() + timedelta(seconds=30)
                    st.error("❌ Invalid credentials. Please check the demo accounts below.")
                    
        with st.expander("🔑 Demo Credentials (Role-Based Access Control)", expanded=True):
            st.markdown("""
            * **Administrator** (Full Access + HDFS Ingestion + Alerts): `admin` / `admin123`
            * **Climate Analyst** (ML Models + MapReduce + Dashboards): `analyst` / `analyst123`
            * **Stakeholder** (Read-Only Visualization & Reports): `viewer` / `viewer123`
            """)

def main_app():
    with st.sidebar:
        st.markdown("## EarthScape OS")
        with st.container(key="sidebar_profile", border=True):
            st.caption("Active operator")
            st.markdown(f"### {st.session_state.user_name}")
            st.caption(f"Role · {st.session_state.user_role}")
        st.divider()
        if "theme_mode" not in st.session_state:
            st.session_state.theme_mode = "Aurora"
        if st.session_state.theme_mode not in (
            "Aurora",
            "Midnight",
            "Solar",
            "Iron Glass",
            "Avengers",
            "Fast & Furious",
        ):
            st.session_state.theme_mode = "Aurora"
        st.selectbox(
            "Interface mode",
            ["Aurora", "Midnight", "Solar", "Iron Glass", "Avengers", "Fast & Furious"],
            index=["Aurora", "Midnight", "Solar", "Iron Glass", "Avengers", "Fast & Furious"].index(
                st.session_state.theme_mode
            ),
            key="theme_mode",
            width="stretch",
        )
        
        navigation = {
            ":material/space_dashboard: Executive climate dashboard": "Executive Climate Dashboard",
            ":material/smart_toy: AI super agent": "AI Super Agent",
            ":material/forum: Climate AI copilot": "Climate AI Copilot",
            ":material/cloud_upload: HDFS data ingestion & storage": "HDFS Data Ingestion & Storage",
            ":material/hub: Hadoop MapReduce & live stream": "Hadoop MapReduce & Live Stream",
            ":material/query_stats: ML predictive & anomaly models": "ML Predictive & Anomaly Models",
            ":material/crisis_alert: Threshold alerts & notifications": "Threshold Alerts & Notifications",
            ":material/monitor_heart: Cluster health & documentation": "Cluster Health & Documentation",
            ":material/menu_book: README": "README",
            ":material/support_agent: Feedback & support desk": "Feedback & Support Desk",
        }
        selected_navigation = st.radio(
            "Navigation",
            list(navigation),
        )
        menu = navigation[selected_navigation]
        
        st.divider()
        if st.button("Logout", icon=":material/logout:", width="stretch"):
            st.session_state.authenticated = False
            st.rerun()

    if st.session_state.theme_mode == "Aurora":
        st.markdown("""
        <style>
        .stApp { background: radial-gradient(circle at 12% 14%, rgba(82,229,255,.18), transparent 28rem), radial-gradient(circle at 88% 78%, rgba(151,117,250,.14), transparent 30rem), #091326 !important; }
        </style>
        """, unsafe_allow_html=True)
    elif st.session_state.theme_mode == "Midnight":
        st.markdown("""
        <style>
        .stApp { background: radial-gradient(circle at 12% 18%, rgba(82,229,255,.09), transparent 26rem), radial-gradient(circle at 88% 72%, rgba(72,85,166,.10), transparent 28rem), #060C18 !important; }
        </style>
        """, unsafe_allow_html=True)
    elif st.session_state.theme_mode == "Solar":
        st.markdown("""
        <style>
        .stApp { background: radial-gradient(circle at 12% 12%, rgba(255,193,82,.18), transparent 28rem), radial-gradient(circle at 88% 78%, rgba(38,211,181,.14), transparent 30rem), #17110A !important; }
        [data-testid="stSidebar"] { border-right-color: rgba(255,193,82,.32) !important; }
        </style>
        """, unsafe_allow_html=True)
    elif st.session_state.theme_mode == "Iron Glass":
        st.markdown("""
        <style>
        .stApp {
            background:
                radial-gradient(circle at 78% 8%, rgba(255,176,32,.22), transparent 24rem),
                radial-gradient(circle at 14% 86%, rgba(218,38,48,.20), transparent 28rem),
                radial-gradient(circle at 50% 40%, rgba(74,232,255,.08), transparent 30rem),
                #090B12 !important;
        }
        [data-testid="stSidebar"] {
            background:
                linear-gradient(180deg, rgba(18,8,12,.94), rgba(8,12,24,.88)),
                radial-gradient(circle at 20% 12%, rgba(255,196,58,.18), transparent 16rem) !important;
            border-right: 1px solid rgba(255,196,58,.34) !important;
            backdrop-filter: blur(22px) saturate(145%);
        }
        [data-testid="stSidebar"] .st-key-sidebar_profile {
            background: linear-gradient(135deg, rgba(255,196,58,.16), rgba(218,38,48,.12)) !important;
            border: 1px solid rgba(255,196,58,.42) !important;
            border-top: 2px solid #FFC43A !important;
            box-shadow: 0 18px 46px rgba(0,0,0,.36), inset 0 1px rgba(255,255,255,.14);
        }
        [data-testid="stSidebar"] [role="radiogroup"] label:has([aria-checked="true"]) {
            background: linear-gradient(90deg, rgba(218,38,48,.38), rgba(255,196,58,.16));
            border-color: rgba(255,196,58,.55);
            box-shadow: inset 3px 0 #FFC43A, 0 8px 24px rgba(0,0,0,.28);
        }
        .st-key-earthscape_command_header {
            background:
                linear-gradient(135deg, rgba(255,255,255,.11), rgba(255,255,255,.035)),
                radial-gradient(circle at 92% 20%, rgba(255,196,58,.18), transparent 12rem),
                rgba(12,14,24,.72) !important;
            border: 1px solid rgba(255,196,58,.38) !important;
            border-left: 4px solid #DA2630 !important;
            box-shadow: 0 24px 70px rgba(0,0,0,.48), inset 0 1px rgba(255,255,255,.18);
            backdrop-filter: blur(24px) saturate(150%);
        }
        [data-testid="stMetric"], [data-testid="stExpander"], [data-testid="stForm"], [data-testid="stDataFrame"] {
            background: linear-gradient(145deg, rgba(255,255,255,.105), rgba(255,255,255,.035)) !important;
            border: 1px solid rgba(255,196,58,.28) !important;
            box-shadow: 0 18px 48px rgba(0,0,0,.38), inset 0 1px rgba(255,255,255,.16);
            backdrop-filter: blur(18px) saturate(145%);
        }
        .stButton>button {
            background: linear-gradient(120deg, rgba(218,38,48,.88), rgba(255,138,32,.78)) !important;
            color: #FFF8E8 !important;
            border: 1px solid rgba(255,196,58,.68) !important;
            box-shadow: 0 10px 28px rgba(218,38,48,.25), inset 0 1px rgba(255,255,255,.20);
        }
        .stButton>button:hover {
            border-color: #FFD76A !important;
            box-shadow: 0 14px 34px rgba(218,38,48,.34), 0 0 22px rgba(255,196,58,.22);
        }
        .earthscape-header-copy .eyebrow,
        .earthscape-header-copy p { color: #F2D58A !important; }
        </style>
        """, unsafe_allow_html=True)
    elif st.session_state.theme_mode == "Avengers":
        st.markdown("""
        <style>
        .stApp {
            background:
                radial-gradient(circle at 82% 10%, rgba(48,116,224,.24), transparent 26rem),
                radial-gradient(circle at 12% 88%, rgba(145,72,210,.18), transparent 28rem),
                linear-gradient(145deg, #070B16, #101827 58%, #07101E) !important;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(7,11,22,.96), rgba(17,25,43,.94)) !important;
            border-right: 1px solid rgba(120,174,255,.42) !important;
            backdrop-filter: blur(22px) saturate(150%);
        }
        [data-testid="stSidebar"] .st-key-sidebar_profile {
            background: linear-gradient(135deg, rgba(48,116,224,.22), rgba(145,72,210,.14)) !important;
            border: 1px solid rgba(120,174,255,.48) !important;
            border-top: 2px solid #78AEFF !important;
            box-shadow: 0 18px 46px rgba(0,0,0,.38), inset 0 1px rgba(255,255,255,.16);
        }
        [data-testid="stSidebar"] [role="radiogroup"] label:has([aria-checked="true"]) {
            background: linear-gradient(90deg, rgba(48,116,224,.42), rgba(145,72,210,.20));
            border-color: rgba(120,174,255,.62);
            box-shadow: inset 3px 0 #78AEFF, 0 8px 24px rgba(0,0,0,.30);
        }
        .st-key-earthscape_command_header {
            background:
                linear-gradient(135deg, rgba(255,255,255,.13), rgba(255,255,255,.035)),
                radial-gradient(circle at 90% 20%, rgba(48,116,224,.24), transparent 13rem),
                rgba(8,14,28,.82) !important;
            border: 1px solid rgba(120,174,255,.48) !important;
            border-left: 4px solid #78AEFF !important;
            box-shadow: 0 24px 70px rgba(0,0,0,.48), inset 0 1px rgba(255,255,255,.18);
            backdrop-filter: blur(24px) saturate(150%);
        }
        [data-testid="stMetric"], [data-testid="stExpander"], [data-testid="stForm"], [data-testid="stDataFrame"],
        [data-testid="stTable"], [data-testid="stPlotlyChart"] {
            background: linear-gradient(145deg, rgba(255,255,255,.105), rgba(255,255,255,.035)) !important;
            border: 1px solid rgba(120,174,255,.30) !important;
            box-shadow: 0 18px 48px rgba(0,0,0,.38), inset 0 1px rgba(255,255,255,.16);
            backdrop-filter: blur(18px) saturate(145%);
        }
        .stButton>button {
            background: linear-gradient(120deg, rgba(31,78,154,.92), rgba(110,66,180,.82)) !important;
            color: #F6FAFF !important;
            border: 1px solid rgba(120,174,255,.62) !important;
        }
        .earthscape-header-copy .eyebrow, .earthscape-header-copy p { color: #AFCFFF !important; }
        </style>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <style>
        .stApp {
            background:
                radial-gradient(circle at 88% 12%, rgba(0,194,255,.16), transparent 25rem),
                radial-gradient(circle at 8% 90%, rgba(0,180,120,.14), transparent 28rem),
                linear-gradient(135deg, #050607, #111416 58%, #090B0D) !important;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(5,6,7,.97), rgba(20,24,24,.94)) !important;
            border-right: 1px solid rgba(0,212,255,.38) !important;
            backdrop-filter: blur(20px) saturate(130%);
        }
        [data-testid="stSidebar"] .st-key-sidebar_profile {
            background: linear-gradient(135deg, rgba(0,212,255,.15), rgba(0,180,120,.12)) !important;
            border: 1px solid rgba(0,212,255,.40) !important;
            border-top: 2px solid #00D4FF !important;
            box-shadow: 0 18px 46px rgba(0,0,0,.44), inset 0 1px rgba(255,255,255,.12);
        }
        [data-testid="stSidebar"] [role="radiogroup"] label:has([aria-checked="true"]) {
            background: linear-gradient(90deg, rgba(0,212,255,.24), rgba(0,180,120,.16));
            border-color: rgba(0,212,255,.55);
            box-shadow: inset 3px 0 #00D4FF, 0 8px 24px rgba(0,0,0,.32);
        }
        .st-key-earthscape_command_header {
            background:
                linear-gradient(135deg, rgba(255,255,255,.10), rgba(255,255,255,.025)),
                radial-gradient(circle at 92% 20%, rgba(0,212,255,.18), transparent 12rem),
                rgba(8,10,12,.88) !important;
            border: 1px solid rgba(0,212,255,.40) !important;
            border-left: 4px solid #00D4FF !important;
            clip-path: polygon(0 0, 96% 0, 100% 28%, 100% 100%, 4% 100%, 0 72%);
            box-shadow: 0 24px 70px rgba(0,0,0,.52), inset 0 1px rgba(255,255,255,.14);
            backdrop-filter: blur(22px) saturate(140%);
        }
        [data-testid="stMetric"], [data-testid="stExpander"], [data-testid="stForm"], [data-testid="stDataFrame"],
        [data-testid="stTable"], [data-testid="stPlotlyChart"] {
            background: linear-gradient(145deg, rgba(255,255,255,.085), rgba(255,255,255,.028)) !important;
            border: 1px solid rgba(0,212,255,.24) !important;
            box-shadow: 0 18px 48px rgba(0,0,0,.42), inset 0 1px rgba(255,255,255,.12);
            backdrop-filter: blur(16px) saturate(140%);
        }
        .stButton>button {
            background: linear-gradient(120deg, rgba(0,112,156,.92), rgba(0,180,120,.78)) !important;
            color: #F4FFFF !important;
            border: 1px solid rgba(0,212,255,.58) !important;
        }
        .earthscape-header-copy .eyebrow, .earthscape-header-copy p { color: #8FEAFF !important; }
        </style>
        """, unsafe_allow_html=True)
    with st.container(key="earthscape_command_header", horizontal=True, vertical_alignment="center", gap="medium"):
        with st.container(key="earthscape_header_icon", width="content"):
            if GLOBE_IMAGE_AVAILABLE:
                try:
                    st.image(
                        GLOBE_IMAGE_PATH,
                        width=68,
                        alt="Earth globe",
                    )
                except Exception:
                    st.markdown(":material/public:", unsafe_allow_html=False)
            else:
                st.markdown(":material/public:", unsafe_allow_html=False)
        st.markdown("""
        <div class="earthscape-header-copy">
            <div class="eyebrow">Earth observation command center · Live network</div>
            <h2>Global Climate Monitoring &amp; Analytics</h2>
            <p>HDFS distributed cluster · Real-time sensor telemetry · Predictive AI</p>
        </div>
        """, unsafe_allow_html=True)

    df = st.session_state.climate_df

    if menu == "AI Super Agent":
        st.subheader("EarthScape AI super agent", icon=":material/smart_toy:")
        provider = st.selectbox(
            "LLM provider",
            ["All", "OpenAI", "DeepSeek", "OpenRouter", "Groq", "Google Gemini"],
            key="super_agent_provider",
        )
        default_models = {
            "All": "",
            "OpenAI": "gpt-4o-mini",
            "DeepSeek": "deepseek-chat",
            "OpenRouter": "openai/gpt-4o-mini",
            "Groq": "llama-3.3-70b-versatile",
            "Google Gemini": "gemini-2.5-flash",
        }
        model = (
            st.text_input("Model", value=default_models[provider], key="super_agent_model")
            if provider != "All"
            else None
        )
        st.caption("Add the provider key locally in secrets.toml; keys should not be shared in chat.")
        if "ai_messages" not in st.session_state:
            st.session_state.ai_messages = []

        for message in st.session_state.ai_messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        topic_options = {
            "Summarize the dataset": "Summarize the active climate dataset",
            "Find anomalies": "Find anomalies in the active climate data",
            "Forecast temperature": "How should I forecast temperature?",
            "Check integration status": "Check MongoDB and integration status",
            "Upload guidance": "How do I upload or ingest climate data?",
        }
        selected_topic = st.pills(
            "Suggested topics",
            list(topic_options),
            key="super_agent_topics",
            label_visibility="collapsed",
        )
        prompt = st.chat_input("Ask the Super Agent to analyze data or operate the portal")
        if not prompt and selected_topic:
            prompt = topic_options[selected_topic]
        if prompt:
            st.session_state.ai_messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)
            with st.chat_message("assistant"):
                with st.status(":shimmer[Super Agent is analyzing]", type="compact") as status:
                    with st.status("Inspecting portal context", type="step"):
                        st.write(f"Dataset: {len(df):,} records")
                    with st.status("Choosing local or LLM analysis", type="step"):
                        st.write("Using configured LLM if available; otherwise local intelligence.")
                    status.update(label="Analysis complete", state="complete")
                answer = llm_super_agent(prompt, df, provider, model)
                if answer is None:
                    answer = local_super_agent(prompt, df)
                st.markdown(answer)
            st.session_state.ai_messages.append({"role": "assistant", "content": answer})

    elif menu == "Climate AI Copilot":
        st.subheader("Climate AI copilot", icon=":material/forum:")
        st.caption("A conversational assistant focused on climate trends, station questions, and next analytical steps.")
        provider = st.selectbox(
            "LLM provider",
            ["All", "OpenAI", "DeepSeek", "OpenRouter", "Groq", "Google Gemini"],
            key="copilot_provider",
        )
        default_models = {
            "All": "",
            "OpenAI": "gpt-4o-mini",
            "DeepSeek": "deepseek-chat",
            "OpenRouter": "openai/gpt-4o-mini",
            "Groq": "llama-3.3-70b-versatile",
            "Google Gemini": "gemini-2.5-flash",
        }
        model = (
            st.text_input("Model", value=default_models[provider], key="copilot_model")
            if provider != "All"
            else None
        )
        if "copilot_messages" not in st.session_state:
            st.session_state.copilot_messages = []

        if not st.session_state.copilot_messages:
            st.info(
                "Try asking about temperature trends, station comparisons, anomalies, or which dashboard view to use.",
                icon=":material/tips_and_updates:",
            )

        for message in st.session_state.copilot_messages:
            with st.chat_message(message["role"], avatar=":material/forest:" if message["role"] == "assistant" else None):
                st.markdown(message["content"])

        copilot_prompt = st.chat_input(
            "Ask about climate trends or station analysis",
            key="climate_copilot_input",
        )
        if copilot_prompt:
            st.session_state.copilot_messages.append({"role": "user", "content": copilot_prompt})
            with st.chat_message("user"):
                st.markdown(copilot_prompt)
            with st.chat_message("assistant", avatar=":material/forest:"):
                answer = llm_super_agent(copilot_prompt, df, provider, model)
                if answer is None:
                    answer = local_super_agent(copilot_prompt, df)
                    if df.empty:
                        answer += " No active climate records are available in the portal."
                st.markdown(answer)
            st.session_state.copilot_messages.append({"role": "assistant", "content": answer})

    elif menu == "Executive Climate Dashboard":
        latest_portal_packet = df.sort_values("Date").iloc[-1] if not df.empty else None
        st.markdown(
            '<div class="earthscape-orbital-header">'
            '<div class="eyebrow">Earth observation command</div>'
            '<h2>Interactive global climate telemetry</h2>'
            '<p>Live station field · anomaly constellation · operational intelligence</p>'
            '</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="earthscape-pulse">'
            '<span><b>ORBITAL GRID</b> · 5 regions</span>'
            '<span><b>DATA CORE</b> · portal telemetry</span>'
            '<span><b>MODEL</b> · anomaly ready</span>'
            '<span><b>NET STATE</b> · nominal</span>'
            '<span><b>LAST PACKET</b> · '
            + (latest_portal_packet["Date"].strftime("%Y-%m-%d %H:%M") if latest_portal_packet is not None else "—")
            + '</span>'
            '</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="earthscape-command-strip">'
            '<span><i></i><b>Sensor field</b> synchronized</span>'
            '<span><i></i><b>Analytics engine</b> operational</span>'
            '<span><i></i><b>Alert channel</b> monitoring</span>'
            '</div>',
            unsafe_allow_html=True,
        )
        dashboard_density = st.segmented_control(
            "Dashboard density",
            ["Comfort", "Compact"],
            default="Comfort",
            key="dashboard_density",
            label_visibility="visible",
        )
        st.markdown(
            '<div class="earthscape-palette-legend">'
            '<span><i class="live"></i>Nominal / live</span>'
            '<span><i class="watch"></i>Watch</span>'
            '<span><i class="critical"></i>Critical / anomaly</span>'
            '<span><i class="context"></i>Context / models</span>'
            '</div>',
            unsafe_allow_html=True,
        )
        @st.fragment(run_every="30s")
        def live_sensor_ticker():
            latest_packet = df.sort_values("Date").iloc[-1] if not df.empty else None
            active_stations = int(df["Station"].nunique()) if not df.empty else 0
            quality = 100.0
            if not df.empty:
                quality = float((1 - df.isna().mean().mean()) * 100)
            anomaly_count = 0
            if not df.empty and {"Temperature_C", "CO2_ppm"}.issubset(df.columns):
                anomaly_count = int(
                    ((pd.to_numeric(df["Temperature_C"], errors="coerce") > 38)
                     | (pd.to_numeric(df["CO2_ppm"], errors="coerce") > 435)).sum()
                )
            t1, t2, t3, t4 = st.columns(4)
            t1.metric("Active stations", active_stations, icon=":material/sensors:", border=True)
            t2.metric("Latest packet", latest_packet["Date"].strftime("%H:%M") if latest_packet is not None else "—", icon=":material/schedule:", border=True)
            t3.metric("Network quality", f"{quality:.1f}%", "live telemetry", icon=":material/monitoring:", border=True)
            t4.metric("Sync status", "Synced", "30 sec refresh", icon=":material/cloud_done:", border=True)
            st.caption(f":green[● Live sensor network] · Refreshed {datetime.now().strftime('%H:%M:%S')}")

        live_sensor_ticker()

        anomaly_count = 0
        if not df.empty and {"Temperature_C", "CO2_ppm"}.issubset(df.columns):
            anomaly_count = int(
                ((pd.to_numeric(df["Temperature_C"], errors="coerce") > 38)
                 | (pd.to_numeric(df["CO2_ppm"], errors="coerce") > 435)).sum()
            )
        latest_alert = st.session_state.alerts_log[0] if st.session_state.alerts_log else None
        latest_alert_text = latest_alert["Metric"] if latest_alert else "No active incident"
        st.markdown(
            '<div class="earthscape-status-grid">'
            f'<div class="earthscape-status-card"><small><i class="earthscape-live-dot"></i>Network</small>'
            f'<strong>{int(df["Station"].nunique()) if not df.empty else 0} stations live</strong><span>Telemetry stream nominal</span></div>'
            f'<div class="earthscape-status-card"><small>Anomaly field</small>'
            f'<strong>{anomaly_count:,} threshold signals</strong><span>Temperature / CO₂ watch</span></div>'
            f'<div class="earthscape-status-card"><small>Latest incident</small>'
            f'<strong>{latest_alert_text}</strong><span>{latest_alert["Severity"] if latest_alert else "Clear"}</span></div>'
            '</div>',
            unsafe_allow_html=True,
        )

        station_options = list(df["Station"].unique())
        constellation_df = df.tail(420).copy()
        if not constellation_df.empty:
            constellation_df["Signal"] = np.where(
                (constellation_df["Temperature_C"] > 38)
                | (constellation_df["CO2_ppm"] > 435),
                "Anomalous",
                "Nominal",
            )
            constellation = px.scatter_3d(
                constellation_df,
                x="Temperature_C",
                y="CO2_ppm",
                z="Humidity_Pct",
                color="Signal",
                symbol="Station",
                hover_name="Station",
                color_discrete_map={"Nominal": "#52E5FF", "Anomalous": "#F72585"},
                opacity=0.82,
                template="plotly_dark",
            )
            constellation.update_layout(
                height=310 if dashboard_density == "Compact" else 360,
                margin=dict(l=0, r=0, t=35, b=0),
                paper_bgcolor="#070D1A",
                scene=dict(
                    bgcolor="#070D1A",
                    xaxis_title="Temperature °C",
                    yaxis_title="CO₂ ppm",
                    zaxis_title="Humidity %",
                ),
            )
            with st.container(border=True):
                st.subheader("Anomaly constellation", icon=":material/hub:")
                st.caption("Three-dimensional climate signal field · magenta nodes indicate threshold anomalies")
                st.plotly_chart(constellation, width="stretch", alt="3D constellation of temperature, CO₂, and humidity signals with anomalous observations highlighted")
        col_f1, col_f2 = st.columns([3, 1])
        with col_f1:
            selected_stations = st.pills(
                "Monitoring stations",
                station_options,
                selection_mode="multi",
                default=station_options,
                key="dashboard_stations",
                width="stretch",
                wrap=True,
            )
        with col_f2:
            metric_choice = st.selectbox(
                "Primary environmental indicator",
                ["Temperature_C", "CO2_ppm", "Humidity_Pct", "Wind_kmh"]
            )

        filtered_df = df[df["Station"].isin(selected_stations)]

        control_col, export_col = st.columns([4, 1])
        with control_col:
            st.caption(
                f"{len(filtered_df):,} records across "
                f"{filtered_df['Station'].nunique() if not filtered_df.empty else 0} selected stations"
            )
        with export_col:
            st.download_button(
                "Export view",
                filtered_df.to_csv(index=False).encode("utf-8"),
                file_name="earthscape_dashboard_view.csv",
                mime="text/csv",
                icon=":material/download:",
                width="stretch",
            )

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Avg temperature", f"{filtered_df['Temperature_C'].mean():.2f} °C", "+1.4 °C vs Baseline", delta_color="inverse", icon=":material/device_thermostat:", border=True)
        k2.metric("Mean CO₂ level", f"{filtered_df['CO2_ppm'].mean():.1f} ppm", "+14.2 ppm", delta_color="inverse", icon=":material/cloud:", border=True)
        k3.metric("Avg humidity", f"{filtered_df['Humidity_Pct'].mean():.1f} %", "-2.1 %", icon=":material/humidity_percentage:", border=True)
        k4.metric("HDFS records processed", f"{len(filtered_df):,}", "99.98% uptime", icon=":material/database:", border=True)

        map_col, detail_col = st.columns([1.55, 1])
        with map_col:
            st.subheader("Global station network", icon=":material/public:")
            if not filtered_df.empty:
                map_rows = []
                for station in filtered_df["Station"].dropna().unique():
                    location = STATION_LOCATIONS.get(station)
                    if location is None:
                        continue
                    station_data = filtered_df[filtered_df["Station"] == station]
                    map_rows.append({
                        "Station": station,
                        "Region": location["region"],
                        "lat": location["lat"],
                        "lon": location["lon"],
                        "Value": float(station_data[metric_choice].mean()),
                    })
                map_df = pd.DataFrame(map_rows)
                if not map_df.empty:
                    latest_by_station = df.sort_values("Date").groupby("Station").tail(1).set_index("Station")
                    health = []
                    for station in map_df["Station"]:
                        latest = latest_by_station.loc[station] if station in latest_by_station.index else None
                        if latest is None or pd.isna(latest["Temperature_C"]) or pd.isna(latest["CO2_ppm"]):
                            health.append("Offline")
                        elif float(latest["Temperature_C"]) > 38 or float(latest["CO2_ppm"]) > 435:
                            health.append("Watch")
                        else:
                            health.append("Nominal")
                    map_df["Health"] = health
                    numeric_values = pd.to_numeric(map_df["Value"], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0)
                    value_min = float(numeric_values.min())
                    value_max = float(numeric_values.max())
                    value_range = value_max - value_min
                    if value_range > 0:
                        map_df["MarkerSize"] = 12 + 20 * ((numeric_values - value_min) / value_range)
                    else:
                        map_df["MarkerSize"] = 22
                    fig_map = px.scatter_geo(
                        map_df,
                        lat="lat",
                        lon="lon",
                        color="Value",
                        size="MarkerSize",
                        hover_name="Station",
                        hover_data={"Region": True, "Health": True, "Value": ":.2f", "MarkerSize": False, "lat": False, "lon": False},
                        projection="natural earth",
                        template="plotly_dark",
                        color_continuous_scale=["#26D3B5", "#72A7FF", "#F72585"],
                    )
                    fig_map.update_layout(
                        height=390,
                        margin=dict(l=0, r=0, t=20, b=0),
                        paper_bgcolor="#070D1A",
                        plot_bgcolor="#070D1A",
                        geo=dict(
                            bgcolor="#070D1A",
                            landcolor="#13233D",
                            lakecolor="#070D1A",
                            oceancolor="#050A14",
                            showcountries=True,
                            countrycolor="#29405F",
                        ),
                        coloraxis_colorbar=dict(title=metric_choice),
                    )
                    st.plotly_chart(fig_map, width="stretch", alt=f"Global map of selected climate stations colored by average {metric_choice}")
                else:
                    st.info("No station coordinates are available for the active selection.")
            else:
                st.info("Select at least one monitoring station to view the global network.")

        with detail_col:
            st.subheader("Station drill-down", icon=":material/travel_explore:")
            drilldown_options = [station for station in station_options if station in selected_stations]
            if drilldown_options:
                drilldown_station = st.selectbox(
                    "Selected station",
                    drilldown_options,
                    key="dashboard_station_drilldown",
                )
                station_detail = df[df["Station"] == drilldown_station].sort_values("Date").tail(30)
                location = STATION_LOCATIONS.get(drilldown_station, {})
                st.caption(f"{location.get('region', 'Unknown region')} · {location.get('lat', '—')}, {location.get('lon', '—')}")
                if not station_detail.empty:
                    latest = station_detail.iloc[-1]
                    d1, d2 = st.columns(2)
                    d1.metric("Temperature", f"{latest['Temperature_C']:.2f} °C", icon=":material/device_thermostat:")
                    d2.metric("CO₂", f"{latest['CO2_ppm']:.1f} ppm", icon=":material/cloud:")
                    d3, d4 = st.columns(2)
                    d3.metric("Humidity", f"{latest['Humidity_Pct']:.1f} %", icon=":material/humidity_percentage:")
                    d4.metric("Wind", f"{latest['Wind_kmh']:.1f} km/h", icon=":material/air:")
                    spark = px.area(
                        station_detail,
                        x="Date",
                        y=metric_choice,
                        template="plotly_dark",
                    )
                    spark.update_traces(line_color="#52E5FF", fillcolor="rgba(82,229,255,.18)")
                    spark.update_layout(
                        height=170,
                        margin=dict(l=0, r=0, t=10, b=0),
                        paper_bgcolor="#070D1A",
                        plot_bgcolor="#070D1A",
                        showlegend=False,
                    )
                    st.plotly_chart(spark, width="stretch", alt=f"Latest 30 readings for {drilldown_station}")
            else:
                st.caption("Select one or more stations to enable drill-down.")

        c1, c2 = st.columns([1.6, 1])
        with c1:
            fig_line = px.line(
                filtered_df, x="Date", y=metric_choice, color="Station",
                title=f"Time-Series Trend: {metric_choice} Across Distributed Nodes",
                template="plotly_dark"
            )
            fig_line.update_layout(plot_bgcolor="#1C2541", paper_bgcolor="#1C2541")
            st.plotly_chart(fig_line, width="stretch", alt=f"Time-series trend of {metric_choice} across monitoring stations")

        with c2:
            station_avg = filtered_df.groupby("Station")[metric_choice].mean().reset_index()
            fig_bar = px.bar(
                station_avg, x="Station", y=metric_choice, color="Station",
                title=f"Regional Comparison ({metric_choice})",
                template="plotly_dark"
            )
            fig_bar.update_layout(plot_bgcolor="#1C2541", paper_bgcolor="#1C2541", showlegend=False)
            st.plotly_chart(fig_bar, width="stretch", alt=f"Regional comparison of {metric_choice} by monitoring station")

        st.subheader("Multi-variable climate correlation matrix", icon=":material/hub:")
        corr = filtered_df[["Temperature_C", "CO2_ppm", "Humidity_Pct", "Wind_kmh"]].corr()
        fig_heat = px.imshow(corr, text_auto=True, color_continuous_scale="Tealgrn", template="plotly_dark")
        fig_heat.update_layout(height=350, plot_bgcolor="#1C2541", paper_bgcolor="#1C2541")
        st.plotly_chart(fig_heat, width="stretch", alt="Correlation matrix for temperature, CO₂, humidity, and wind")

    elif menu == "HDFS Data Ingestion & Storage":
        st.subheader("🗄️ Hadoop Distributed File System (HDFS) Ingestion Pipeline")
        if st.session_state.user_role == "Stakeholder":
            st.warning("🔒 Read-Only Access: Only Administrators and Climate Analysts can ingest new datasets into HDFS.")
        else:
            col_up1, col_up2 = st.columns([1.5, 1])
            with col_up1:
                uploaded_file = st.file_uploader("📤 Upload Climate Dataset (CSV / JSON formats supported)", type=["csv", "json"])
                if uploaded_file is not None:
                    try:
                        new_data = pd.read_csv(uploaded_file) if uploaded_file.name.endswith(".csv") else pd.read_json(uploaded_file)
                        st.success(f"✅ File `{uploaded_file.name}` validated! Partitioning across 3 HDFS DataNodes...")
                        if set(["Date", "Station", "Temperature_C", "CO2_ppm"]).issubset(new_data.columns):
                            new_data["Date"] = pd.to_datetime(new_data["Date"])
                            st.session_state.climate_df = pd.concat([st.session_state.climate_df, new_data], ignore_index=True)
                            STORE.save_climate(st.session_state.climate_df)
                            st.toast("Dataset successfully committed to HDFS!", icon="🗄️")
                        else:
                            st.info("Previewing uploaded schema (standard columns: Date, Station, Temperature_C, CO2_ppm).")
                        st.dataframe(new_data.head(10), alt="Preview of the uploaded climate dataset")
                    except Exception as e:
                        st.error(f"Ingestion Error: {e}")

            with col_up2:
                st.markdown("### 🗂️ HDFS Partition Architecture")
                st.info("""
                * **NameNode:** `hdfs://earthscape-master:9000`
                * **Replication Factor:** `3x (Fault-Tolerant)`
                * **Block Size:** `128 MB`
                * **Partition Strategy:** `/climate_data/year=2026/station_id/`
                * **Encryption:** `AES-256 Transparent Data Encryption`
                """)

        st.divider()
        st.subheader("📋 Active HDFS Data Lake Explorer")
        st.dataframe(df.tail(50), alt="Latest 50 records in the active climate data lake")
        csv_export = df.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Export Partitioned Dataset (CSV)", data=csv_export, file_name="earthscape_hdfs_export.csv", mime="text/csv")

    elif menu == "Hadoop MapReduce & Live Stream":
        st.subheader("⚙️ Parallel MapReduce Batch Processing & Real-Time Sensor Stream")
        tab1, tab2 = st.tabs(["🗺️ Run Hadoop MapReduce Job", "📡 Real-Time IoT Sensor Stream"])
        
        with tab1:
            st.markdown("Execute a simulated **MapReduce Aggregation Job** across distributed nodes to clean missing records and calculate station statistics.")
            if st.button("▶️ Execute MapReduce Job (map -> shuffle -> reduce)", type="primary"):
                progress = st.progress(0, text="Initializing Hadoop YARN ResourceManager...")
                time.sleep(0.5)
                progress.progress(35, text="Map Phase: Splitting climate blocks across 4 worker nodes...")
                time.sleep(0.6)
                progress.progress(70, text="Shuffle & Sort: Grouping key-value pairs by Weather Station...")
                time.sleep(0.6)
                progress.progress(100, text="Reduce Phase Complete! Output written to /hdfs/output/part-r-00000")
                
                mr_result = df.groupby("Station").agg(
                    Total_Records=("Temperature_C", "count"),
                    Mean_Temp_C=("Temperature_C", "mean"),
                    Max_Temp_C=("Temperature_C", "max"),
                    Mean_CO2_ppm=("CO2_ppm", "mean")
                ).round(2).reset_index()
                
                st.success("✅ MapReduce Job `job_1733935600_0042` succeeded in 1.72s")
                st.dataframe(mr_result, alt="MapReduce station-level climate statistics")

        with tab2:
            st.markdown("Simulate **Apache Kafka / Spark Streaming** ingesting live satellite & weather buoy packets.")
            if st.button("📡 Stream 15 Live Sensor Packets"):
                stream_placeholder = st.empty()
                live_rows = []
                for i in range(15):
                    station = np.random.choice(df["Station"].unique())
                    new_temp = round(np.random.uniform(-10, 44), 2)
                    new_co2 = round(np.random.uniform(410, 455), 2)
                    packet = {
                        "Timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                        "Node": station,
                        "Temp (°C)": new_temp,
                        "CO2 (ppm)": new_co2,
                        "Status": "⚠️ ANOMALY" if (new_temp > 40 or new_co2 > 445) else "✅ NORMAL"
                    }
                    live_rows.insert(0, packet)
                    stream_placeholder.dataframe(pd.DataFrame(live_rows), alt="Latest simulated live sensor packets")
                    time.sleep(0.2)
                st.toast("Real-time micro-batch synced with HDFS!", icon="⚡")

    elif menu == "ML Predictive & Anomaly Models":
        st.subheader("🤖 Machine Learning: Climate Trend Forecasting & Anomaly Detection")
        col_ml1, col_ml2 = st.columns(2)
        
        with col_ml1:
            st.markdown("### 📈 Future Temperature & CO₂ Projection")
            target_station = st.selectbox("Select Station for Forecast", df["Station"].unique())
            days_ahead = st.slider("Forecast Horizon (Days Ahead)", 30, 365, 90)
            
            st_df = df[df["Station"] == target_station].copy().sort_values("Date")
            st_df["Day_Index"] = np.arange(len(st_df))
            
            model = LinearRegression()
            model.fit(st_df[["Day_Index"]], st_df["Temperature_C"])
            
            future_idx = np.arange(len(st_df), len(st_df) + days_ahead).reshape(-1, 1)
            future_preds = model.predict(future_idx)
            future_dates = pd.date_range(start=st_df["Date"].max() + timedelta(days=1), periods=days_ahead)
            residuals = st_df["Temperature_C"].to_numpy() - model.predict(st_df[["Day_Index"]])
            residual_std = float(np.std(residuals))
            confidence_growth = 1 + np.linspace(0, 0.35, days_ahead)
            upper_band = future_preds + (1.96 * residual_std * confidence_growth)
            lower_band = future_preds - (1.96 * residual_std * confidence_growth)
            model_r2 = float(model.score(st_df[["Day_Index"]], st_df["Temperature_C"]))
            
            fig_pred = go.Figure()
            fig_pred.add_trace(go.Scatter(x=st_df["Date"], y=st_df["Temperature_C"], mode="lines", name="Historical Temp"))
            fig_pred.add_trace(go.Scatter(x=future_dates, y=future_preds, mode="lines", name="ML Forecast", line=dict(dash="dash", color="#00E5A0")))
            fig_pred.add_trace(go.Scatter(
                x=np.concatenate([future_dates, future_dates[::-1]]),
                y=np.concatenate([upper_band, lower_band[::-1]]),
                fill="toself",
                fillcolor="rgba(82,229,255,.16)",
                line=dict(color="rgba(82,229,255,0)"),
                hoverinfo="skip",
                name="95% confidence",
            ))
            fig_pred.update_layout(title=f"{days_ahead}-Day Temperature Forecast ({target_station})", template="plotly_dark", plot_bgcolor="#1C2541", paper_bgcolor="#1C2541")
            st.plotly_chart(fig_pred, width="stretch", alt=f"Historical temperature and {days_ahead}-day forecast for {target_station}")
            st.caption(f":material/auto_graph: Linear trend model · R² {model_r2:.3f} · 95% confidence band")

        with col_ml2:
            st.markdown("### 🔍 Unsupervised Climate Anomaly Detection")
            contamination = st.slider("Anomaly Sensitivity Threshold", 0.01, 0.15, 0.05)
            
            iso = IsolationForest(contamination=contamination, random_state=42)
            df_anom = df.copy()
            df_anom["Anomaly"] = iso.fit_predict(df_anom[["Temperature_C", "CO2_ppm"]])
            df_anom["Type"] = df_anom["Anomaly"].map({1: "Normal Pattern", -1: "Climate Anomaly"})
            
            fig_anom = px.scatter(
                df_anom, x="Temperature_C", y="CO2_ppm", color="Type",
                color_discrete_map={"Normal Pattern": "#3A86FF", "Climate Anomaly": "#FF006E"},
                title="Isolation Forest: CO₂ vs Temperature Outliers",
                template="plotly_dark"
            )
            fig_anom.update_layout(plot_bgcolor="#1C2541", paper_bgcolor="#1C2541")
            st.plotly_chart(fig_anom, width="stretch", alt="CO₂ and temperature observations classified as normal or anomalous")
            
        anomalies_detected = df_anom[df_anom["Anomaly"] == -1]
        st.info(f"🧠 **Model Insight:** Isolation Forest flagged **{len(anomalies_detected)} extreme weather/emission events** across the historical dataset.")

    elif menu == "Threshold Alerts & Notifications":
        st.subheader("Automated threshold alerting & stakeholder notifications", icon=":material/crisis_alert:")
        col_a1, col_a2 = st.columns([1, 1.5])
        with col_a1:
            st.markdown("### Configure alert rules")
            temp_thresh = st.number_input("Max Temperature Threshold (°C)", value=38.0)
            co2_thresh = st.number_input("Critical CO₂ Threshold (ppm)", value=435.0)
            
            if st.button("Scan HDFS data for threshold breaches", icon=":material/radar:", type="primary"):
                breaches = df[(df["Temperature_C"] > temp_thresh) | (df["CO2_ppm"] > co2_thresh)]
                if not breaches.empty:
                    latest = breaches.iloc[-1]
                    st.session_state.alerts_log.insert(0, {
                        "Time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Station": latest["Station"],
                        "Metric": f"Temp: {latest['Temperature_C']}°C / CO2: {latest['CO2_ppm']}ppm",
                        "Value": "THRESHOLD EXCEEDED",
                        "Severity": "CRITICAL",
                        "Status": "Open"
                    })
                    STORE.save_alert(st.session_state.alerts_log[0])
                    st.error(f"🚨 {len(breaches)} threshold breaches detected! Alert dispatched to stakeholders.")
                else:
                    st.success("✅ All sensors are within safe climate thresholds.")

        with col_a2:
            @st.fragment(run_every="30s")
            def live_alert_center():
                alerts_df = pd.DataFrame(st.session_state.alerts_log)
                critical_count = int(alerts_df["Severity"].eq("CRITICAL").sum()) if not alerts_df.empty and "Severity" in alerts_df else 0
                high_count = int(alerts_df["Severity"].eq("HIGH").sum()) if not alerts_df.empty and "Severity" in alerts_df else 0
                m1, m2, m3 = st.columns(3)
                m1.metric("Open incidents", len(alerts_df), icon=":material/emergency_home:", border=True)
                m2.metric("Critical", critical_count, icon=":material/error:", border=True)
                m3.metric("High", high_count, icon=":material/warning:", border=True)
                st.caption(f":green[● Live] · Last refreshed {datetime.now().strftime('%H:%M:%S')} · refreshes every 30 seconds")
                if alerts_df.empty:
                    st.success("No active threshold incidents.")
                else:
                    st.dataframe(alerts_df, width="stretch", hide_index=True, alt="Live climate threshold incident and alert log")
                    if "Status" not in alerts_df.columns:
                        alerts_df["Status"] = "Open"
                    actionable = alerts_df[alerts_df["Status"].isin(["Open", "Acknowledged"])]
                    if not actionable.empty:
                        alert_index = st.selectbox(
                            "Incident",
                            range(len(actionable)),
                            format_func=lambda i: f"{actionable.iloc[i]['Severity']} · {actionable.iloc[i]['Station']} · {actionable.iloc[i]['Time']}",
                            key="incident_action_target",
                        )
                        a1, a2 = st.columns(2)
                        if a1.button("Acknowledge", icon=":material/notification_important:", width="stretch"):
                            original_index = actionable.index[alert_index]
                            st.session_state.alerts_log[original_index]["Status"] = "Acknowledged"
                            st.toast("Incident acknowledged", icon=":material/check:")
                            st.rerun()
                        if a2.button("Resolve", icon=":material/task_alt:", width="stretch"):
                            original_index = actionable.index[alert_index]
                            st.session_state.alerts_log[original_index]["Status"] = "Resolved"
                            st.toast("Incident resolved", icon=":material/check_circle:")
                            st.rerun()

            st.markdown("### Live incident center")
            live_alert_center()

    elif menu == "Cluster Health & Documentation":
        st.subheader("🖥️ System Performance Monitoring & Architecture Docs")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("🟢 Cluster Uptime", "99.96%", "SLA Target: 99.0%")
        m2.metric("⚡ YARN CPU Load", "42.8%", "4 Worker Nodes Active")
        m3.metric("💾 HDFS Storage Used", "18.4 TB / 50 TB", "36.8% Capacity")
        m4.metric("🔄 Auto-Backup Status", "Healthy", "Last Snapshot: 1 hr ago")

        st.divider()
        st.subheader("External integration configuration")
        st.caption(f"Runtime Python: {sys.executable}")
        st.caption(f"Persistence: {'MongoDB' if STORE.__class__.__name__ == 'MongoStore' else 'SQLite fallback'}")
        statuses = integration_status()
        for name, status in statuses.items():
            if status["configured"]:
                detail = status.get("detail")
                st.success(f"{name}: configured" + (f" ({detail})" if detail else ""))
            else:
                st.warning(
                    f"{name}: not configured. Required variables: "
                    + ", ".join(status["variables"])
                )
        if st.button("Probe configured HDFS/YARN endpoints", type="secondary"):
            for name in ("HDFS (WebHDFS)", "Hadoop YARN"):
                result = check_live_endpoint(name)
                if result["live"]:
                    st.success(f"{name}: live ({result['detail']})")
                else:
                    st.error(f"{name}: unavailable ({result['detail']})")
            mongo_result = check_mongodb()
            if mongo_result["live"]:
                st.success(f"MongoDB: live ({mongo_result['detail']})")
            else:
                st.error(f"MongoDB: unavailable ({mongo_result['detail']})")
        
        st.divider()
        with st.expander("📘 System Architecture & Data Flow Diagram (DFD Overview)", expanded=True):
            st.markdown("""
            1. **Data Sources:** Satellite imagery telemetry, ground weather stations, and oceanic IoT sensors.
            2. **Ingestion Layer:** Batch CSV/JSON uploads & real-time streaming queues partitioned by region and date.
            3. **Storage Layer (HDFS):** Fault-tolerant storage with `3x` block replication and `AES-256` encryption.
            4. **Processing Layer:** Parallel MapReduce jobs (`mapreduce_job.py`) for aggregation & missing-value imputation.
            5. **Analytics & ML Layer:** Scikit-Learn Linear Regression for trend forecasting & Isolation Forest for anomaly detection.
            6. **Presentation Layer:** Role-based Streamlit web portal with interactive Plotly visualizations and automated threshold alerts.
            """)
            
        with st.expander("❓ User Guide & FAQs"):
            st.markdown("""
            * **How do I upload new climate records?** Navigate to *HDFS Data Ingestion & Storage* (requires Administrator or Climate Analyst role) and upload a CSV/JSON file.
            * **How are anomalies calculated?** Our unsupervised Isolation Forest model isolates statistical outliers in multi-dimensional temperature and CO₂ space.
            """)

    elif menu == "README":
        with st.container(border=True, key="readme-empty-card"):
            st.markdown(
                '<div class="earthscape-readme-heading">'
                '<span class="earthscape-readme-heading-icon">▣</span>'
                '<strong>README</strong>'
                "</div>",
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="earthscape-readme-empty">'
                '<div class="earthscape-readme-book" aria-hidden="true">▱</div>'
                '<h3>Add a README</h3>'
                '<p>Help people interested in this project understand your project.</p>'
                "</div>",
                unsafe_allow_html=True,
            )
            left, center, right = st.columns([1, 1, 1])
            with center:
                st.link_button(
                    "Add a README",
                    "app/static/README.md",
                    icon=":material/add:",
                    width="stretch",
                )

    elif menu == "Feedback & Support Desk":
        st.subheader("💬 EarthScape Technical Support & Stakeholder Feedback")
        with st.form("support_form"):
            issue_type = st.selectbox("Category", ["Data Pipeline Issue", "Anomaly Alert False Positive", "Feature Request", "General Feedback"])
            priority = st.select_slider("Priority Level", options=["Low", "Medium", "High", "Urgent"])
            message = st.text_area("Describe your issue or feedback")
            submit_ticket = st.form_submit_button("Submit Ticket 📩")
            
            if submit_ticket and message.strip():
                ticket = {
                    "Ticket ID": f"ESC-{100 + len(st.session_state.tickets)}",
                    "Submitted By": st.session_state.user_name,
                    "Category": issue_type,
                    "Priority": priority,
                    "Message": message,
                    "Status": "Open"
                }
                st.session_state.tickets.insert(0, ticket)
                STORE.save_ticket(ticket)
                st.success("✅ Support ticket logged! Our Big Data Engineering team will respond shortly.")
                
        if st.session_state.tickets:
            st.markdown("### 🎫 Your Submitted Tickets")
            st.dataframe(pd.DataFrame(st.session_state.tickets), alt="Submitted support tickets")

if st.session_state.authenticated:
    main_app()
else:
    login_page()
