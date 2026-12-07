from __future__ import annotations

import html
import json
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import streamlit as st
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from auth_service import (
    USERNAME_RE, authenticate_user, change_password, delete_user, register_user,
)
from database import (
    Record, User, count_users, create_record, delete_record, get_record,
    get_session_factory, get_user, init_database, list_records, list_users,
    save_user_profile, update_record, user_to_dict,
)

try:
    from streamlit_autorefresh import st_autorefresh
except ImportError:  # Manual quote controls still work if the optional helper is missing.
    st_autorefresh = None


# -----------------------------------------------------------------------------
# DailyFit visual system: navy, glacier blue and electric lime.
# This is a Streamlit-native reimplementation of the supplied Flask UI.
# -----------------------------------------------------------------------------
st.set_page_config(page_title="DailyFit // Train Different", page_icon="🏋️", layout="wide", initial_sidebar_state="collapsed")

CSS = r"""
<style>
:root {
  --df-bg:#07172b; --df-bg2:#0b2039; --df-panel:#102947; --df-surface:#143357;
  --df-surface2:#1a416b; --df-line:#2d527c; --df-text:#f3f8ff; --df-muted:#a9bfd9;
  --df-lime:#e9f55a; --df-cyan:#8fd0f5; --df-good:#7fe3b0; --df-danger:#ff9292;
  --df-shadow:0 22px 60px rgba(0,0,0,.28);
}
html, body, [class*="css"] { font-family:Inter,"Segoe UI",system-ui,-apple-system,sans-serif; }
.stApp {
  color:var(--df-text);
  background:
    radial-gradient(1000px 620px at 88% -8%, rgba(143,208,245,.15), transparent 62%),
    radial-gradient(820px 560px at -12% 100%, rgba(233,245,90,.07), transparent 65%),
    linear-gradient(145deg,#07172b 0%,#0a1d35 48%,#08182d 100%);
}
/* Remove Streamlit's floating chrome; DailyFit provides its own navigation. */
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer {
  display:none !important; height:0 !important; visibility:hidden !important;
}
[data-testid="stAppViewContainer"] > .main { background:transparent; }
.block-container { max-width:1600px; padding:1.5rem clamp(1.1rem,3vw,3rem) 4rem; }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#0b2039,#07172b); border-right:1px solid var(--df-line); }
[data-testid="stSidebar"] * { color:var(--df-text); }
[data-testid="stVerticalBlockBorderWrapper"] {
  background:linear-gradient(145deg,rgba(20,51,87,.92),rgba(12,34,60,.95)) !important;
  border:1px solid rgba(68,112,153,.65) !important;
  border-radius:22px !important;
  box-shadow:0 14px 38px rgba(0,0,0,.18);
  padding:2px;
}
[data-testid="stVerticalBlockBorderWrapper"] > div { gap:.65rem; }
[data-testid="stMetric"] {
  background:linear-gradient(145deg,#14365c,#0e2745);
  border:1px solid var(--df-line); border-radius:18px; padding:16px 18px;
  box-shadow:0 10px 26px rgba(0,0,0,.16);
}
[data-testid="stMetricLabel"] p { color:var(--df-muted)!important; font-weight:700; }
[data-testid="stMetricValue"] { color:var(--df-lime)!important; font-weight:900; letter-spacing:-.04em; }
h1,h2,h3,h4 { color:var(--df-text)!important; letter-spacing:-.04em; }
h1 { font-weight:900!important; }
h2 { font-weight:850!important; }
h3 { font-weight:800!important; }
p,li,label { color:var(--df-text); }
small,.df-muted { color:var(--df-muted)!important; }
.stCaption, [data-testid="stCaptionContainer"] { color:var(--df-muted)!important; }
hr { border-color:rgba(71,111,150,.55)!important; }
/* Inputs */
[data-baseweb="input"] > div, [data-baseweb="select"] > div,
[data-baseweb="textarea"] > div, [data-testid="stDateInput"] input,
[data-testid="stTimeInput"] input {
  background:#0a2039!important; border:1px solid #355a81!important;
  border-radius:13px!important; color:var(--df-text)!important;
  min-height:46px;
}
input,textarea { color:var(--df-text)!important; }
[data-baseweb="input"] input::placeholder, textarea::placeholder { color:#819ab6!important; }
[data-baseweb="input"] > div:focus-within, [data-baseweb="select"] > div:focus-within,
[data-baseweb="textarea"] > div:focus-within { border-color:var(--df-lime)!important; box-shadow:0 0 0 2px rgba(233,245,90,.13)!important; }
[data-testid="stCheckbox"] label, [data-testid="stRadio"] label { color:#dce9f7!important; }
[data-testid="stCheckbox"] input:checked + div { background:var(--df-lime)!important; border-color:var(--df-lime)!important; }
/* Buttons */
.stButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] > button {
  min-height:44px; padding:.55rem 1rem; border-radius:13px!important;
  border:1px solid #385e85!important; background:linear-gradient(145deg,#1c426d,#17385e)!important;
  color:#f3f8ff!important; font-weight:800!important; transition:all .16s ease;
  box-shadow:0 5px 15px rgba(0,0,0,.12);
}
.stButton > button:hover, .stFormSubmitButton > button:hover, [data-testid="stPopover"] > button:hover {
  transform:translateY(-1px); border-color:var(--df-cyan)!important; color:#fff!important;
  box-shadow:0 10px 22px rgba(0,0,0,.2);
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
  background:linear-gradient(110deg,#e9f55a,#d8ee48)!important; border-color:transparent!important;
  color:#081a2e!important; box-shadow:0 9px 23px rgba(220,240,70,.18);
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {
  background:linear-gradient(110deg,#f2ff78,#e0f35b)!important; color:#07172b!important;
}
.stButton > button:disabled { opacity:.52; }
/* Navigation */
.df-nav-brand { display:flex; align-items:center; gap:10px; min-height:44px; font-size:1.7rem; font-weight:950; letter-spacing:-.07em; }
.df-nav-brand .mark { width:35px; height:35px; display:grid; place-items:center; border-radius:11px; color:#081a2e; background:var(--df-lime); font-size:1.15rem; box-shadow:0 7px 20px rgba(233,245,90,.18); }
.df-nav-brand .daily { color:#f3f8ff; } .df-nav-brand .fit { color:var(--df-lime); }
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-nav-brand) { padding:8px 12px!important; background:rgba(9,28,49,.9)!important; border-color:rgba(62,101,140,.55)!important; box-shadow:0 12px 34px rgba(0,0,0,.18); }
[class*="st-key-nav_"] button { min-height:44px!important; padding:.45rem .65rem!important; white-space:nowrap!important; font-size:.91rem!important; }
[class*="st-key-nav_"] button[kind="primary"] { background:var(--df-lime)!important; color:#07172b!important; }
/* Tabs, expanders, alerts and uploaders */
[data-baseweb="tab-list"] { gap:8px; border-bottom:1px solid rgba(68,112,153,.55); }
[data-baseweb="tab"] { color:var(--df-muted)!important; font-weight:750!important; padding:12px 16px!important; }
[aria-selected="true"][data-baseweb="tab"] { color:var(--df-lime)!important; border-bottom-color:var(--df-lime)!important; }
[data-testid="stExpander"] { border:1px solid var(--df-line)!important; border-radius:15px!important; background:rgba(15,39,66,.75)!important; }
[data-testid="stAlert"] { border-radius:15px!important; border:1px solid rgba(90,140,180,.4)!important; }
[data-testid="stFileUploader"] section { background:#0a2039!important; border:1px dashed #41678d!important; border-radius:16px!important; }
[data-testid="stPopoverBody"] { background:#102947!important; border:1px solid var(--df-line)!important; border-radius:16px!important; }
/* Login hero */
.df-hero {
  min-height:650px; border:1px solid rgba(71,120,164,.72); border-radius:30px;
  padding:clamp(28px,4vw,58px); display:flex; flex-direction:column; justify-content:space-between;
  position:relative; overflow:hidden; isolation:isolate;
  background:radial-gradient(420px 360px at 90% 30%,rgba(233,245,90,.14),transparent 70%),
    linear-gradient(145deg,#14395f 0%,#0e2848 54%,#0a1d35 100%);
  box-shadow:0 26px 80px rgba(0,0,0,.3);
}
.df-hero:before { content:""; position:absolute; inset:0; z-index:-1; opacity:.34;
  background-image:linear-gradient(rgba(155,203,232,.08) 1px,transparent 1px),linear-gradient(90deg,rgba(155,203,232,.08) 1px,transparent 1px);
  background-size:34px 34px; mask-image:linear-gradient(140deg,#000,transparent 80%); }
.df-hero:after { content:""; position:absolute; width:470px;height:470px; right:-160px;top:10%;z-index:-1;border-radius:50%;
  background:radial-gradient(circle at 40% 40%,rgba(233,245,90,.21),transparent 65%); }
.df-logo { font-size:1.7rem; font-weight:950; letter-spacing:-.07em; color:var(--df-text); }
.df-logo span { color:var(--df-lime); }
.df-hero-mark { position:absolute; right:2%; top:22%; font-size:clamp(9rem,18vw,15rem); opacity:.19; z-index:0; transform:rotate(-18deg); filter:drop-shadow(0 15px 22px rgba(0,0,0,.25)); }
.df-eyebrow { display:inline-flex;align-items:center;gap:9px;width:max-content;border:1px solid #4e7291;border-radius:99px;padding:8px 13px;color:#e5f3ff;background:rgba(5,25,45,.35);font-size:.68rem;font-weight:900;letter-spacing:.15em; }
.df-dot { display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--df-lime);box-shadow:0 0 16px var(--df-lime); }
.df-hero-title { font-size:clamp(3rem,5.8vw,5.6rem);line-height:.96;font-weight:950;letter-spacing:-.078em;margin:24px 0 18px;max-width:690px;position:relative;z-index:2; }
.df-hero-title em { color:var(--df-lime);font-style:normal; }
.df-hero-copy { max-width:500px;color:#bfd2e5;font-size:1.04rem;line-height:1.78;position:relative;z-index:2; }
.df-features { display:grid;grid-template-columns:repeat(3,1fr);gap:10px;position:relative;z-index:2;margin-top:28px; }
.df-feature { border:1px solid #3b6288;border-radius:17px;padding:15px;background:rgba(7,28,49,.65);backdrop-filter:blur(8px);min-height:102px; }
.df-feature b { display:block;color:var(--df-lime);font-size:.66rem;letter-spacing:.13em; }
.df-feature strong { display:block;margin-top:7px;font-size:.9rem;line-height:1.25; }
.df-feature small { display:block;margin-top:5px;font-size:.72rem;color:#a9c2dc; }
/* Login card: real Streamlit container, not split HTML tags around widgets. */
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-auth-kicker) {
  max-width:590px; margin:0 auto; padding:clamp(24px,3vw,42px)!important;
  border-radius:27px!important; border-color:rgba(73,118,158,.72)!important;
  background:linear-gradient(155deg,rgba(20,49,82,.98),rgba(10,30,53,.98))!important;
  box-shadow:0 28px 84px rgba(0,0,0,.36)!important;
}
.df-auth-kicker { color:var(--df-lime);font-size:.72rem;font-weight:950;text-transform:uppercase;letter-spacing:.17em;margin-bottom:7px; }
.df-auth-note { color:#a9bfd9;font-size:.78rem;line-height:1.65;padding-top:12px;border-top:1px solid rgba(68,112,153,.35);margin-top:8px; }
/* Dashboard */
.df-dashboard-intro { margin:5px 0 18px; }
.df-overline { color:var(--df-cyan);font-size:.68rem;font-weight:900;letter-spacing:.16em;text-transform:uppercase;margin-bottom:8px; }
.df-greeting { color:var(--df-text);font-size:clamp(1.8rem,2.5vw,2.35rem);font-weight:950;letter-spacing:-.06em;line-height:1.1;margin:0; }
.df-subline { color:var(--df-muted);font-size:.94rem;margin-top:8px; }
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-today-card) {
  background:radial-gradient(600px 240px at 100% 0%,rgba(143,208,245,.12),transparent 70%),linear-gradient(140deg,#15385e,#102847)!important;
  border-color:#3a628b!important; padding:18px 20px!important; box-shadow:0 15px 36px rgba(0,0,0,.2)!important;
}
.df-today-card { display:flex; flex-direction:column; gap:7px; min-height:94px; justify-content:center; }
.df-today-label { color:var(--df-cyan);font-size:.68rem;font-weight:900;letter-spacing:.15em; }
.df-today-title { color:var(--df-lime);font-size:clamp(1.8rem,2.6vw,2.35rem);line-height:1.04;font-weight:950;letter-spacing:-.06em; }
.df-today-copy { color:#bed1e5;font-size:.88rem; }
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-home-tile) {
  min-height:205px; padding:17px!important; background:linear-gradient(145deg,rgba(21,56,94,.98),rgba(13,36,63,.98))!important;
  border-color:rgba(61,102,145,.8)!important; box-shadow:0 15px 36px rgba(0,0,0,.2)!important;
  transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease;
}
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-home-tile):hover { border-color:var(--df-cyan)!important; box-shadow:0 20px 42px rgba(0,0,0,.25)!important; }
.df-home-tile { min-height:110px; display:flex; flex-direction:column; justify-content:space-between; gap:8px; }
.df-home-icon { width:48px;height:48px;display:grid;place-items:center;border-radius:15px;background:rgba(143,208,245,.13);font-size:1.55rem;border:1px solid rgba(143,208,245,.2); }
.df-home-title { color:var(--df-text);font-size:1.18rem;font-weight:900;letter-spacing:-.035em;margin-top:9px; }
.df-home-copy { color:var(--df-muted);font-size:.84rem;line-height:1.45;margin-top:4px; }
.df-home-accent { color:var(--df-lime);font-weight:850; }
/* Motivation */
.df-quote { min-height:355px;border:1px solid rgba(69,115,158,.8);border-radius:25px;padding:27px;display:flex;flex-direction:column;justify-content:space-between;position:relative;overflow:hidden;
  background:radial-gradient(420px 250px at 100% 0%,rgba(143,208,245,.22),transparent 70%),radial-gradient(320px 260px at 0% 100%,rgba(233,245,90,.09),transparent 72%),linear-gradient(150deg,#183d65,#102744);
  box-shadow:0 18px 48px rgba(0,0,0,.24); }
.df-quote:after { content:"";position:absolute;width:180px;height:180px;right:-65px;bottom:-70px;border:1px solid rgba(143,208,245,.19);border-radius:50%;box-shadow:0 0 0 20px rgba(143,208,245,.035),0 0 0 42px rgba(143,208,245,.025); }
.df-quote-title { color:var(--df-cyan);font-size:.72rem;font-weight:900;letter-spacing:.14em; }
.df-quote-heading { font-size:1.22rem;font-weight:850;margin-top:8px;letter-spacing:-.03em; }
.df-quote-mark { color:var(--df-lime);font-family:Georgia,serif;font-size:4.2rem;line-height:.55; }
.df-quote-text { font-size:clamp(1.25rem,1.7vw,1.65rem);line-height:1.37;font-weight:900;letter-spacing:-.04em;margin:18px 0 14px;color:#f5f8ff; }
.df-quote-foot { color:#a9c1d9;font-size:.69rem;font-weight:800;letter-spacing:.1em; }
/* Feature pages and data cards */
.df-section-kicker { color:var(--df-cyan);font-size:.7rem;font-weight:900;letter-spacing:.14em;text-transform:uppercase; }
[data-testid="stDataFrame"], [data-testid="stTable"] { border:1px solid var(--df-line);border-radius:14px;overflow:hidden; }
[data-testid="stProgressBar"] > div > div { background:var(--df-lime)!important; }
.df-short-wrap { max-width:340px;margin:0 auto; }
[data-testid="stVideo"] { max-width:340px!important;width:100%!important;margin:0 auto!important;overflow:hidden;border-radius:20px!important;border:1px solid var(--df-line);background:#02070d;box-shadow:0 18px 38px rgba(0,0,0,.3); }
[data-testid="stVideo"] video { width:100%!important;aspect-ratio:9/15!important;height:auto!important;max-height:570px!important;object-fit:cover!important;background:#000; }
[data-testid="stImage"] img { border-radius:16px; }
/* Responsive */

.df-session-clock { color:var(--df-lime);font-size:clamp(2.2rem,5vw,3.5rem);font-weight:950;letter-spacing:.04em;font-variant-numeric:tabular-nums;line-height:1.1;margin:8px 0 3px; }
.df-feature-heading { color:var(--df-cyan);font-size:.7rem;font-weight:950;letter-spacing:.16em;margin:20px 0 11px; }
.df-home-helper { color:#d3e4f3;font-size:.75rem;font-weight:800;margin-top:13px;padding-top:10px;border-top:1px solid rgba(81,124,162,.35); }
.df-home-helper span { color:var(--df-lime);float:right;font-size:1rem; }
.df-activity-grid { display:grid;grid-template-columns:repeat(14,minmax(0,1fr));gap:7px;margin:8px 0 18px; }
.df-activity-cell { min-height:64px;display:flex;flex-direction:column;align-items:center;justify-content:center;border:1px solid var(--df-line);border-radius:12px;background:#0d2541;color:var(--df-muted);gap:2px; }
.df-activity-cell.active { background:linear-gradient(150deg,#d9ed50,#a8c53e);border-color:#e9f55a;color:#081a2e;box-shadow:0 6px 18px rgba(233,245,90,.1); }
.df-activity-cell b { font-size:.95rem;line-height:1.1; }.df-activity-cell small { font-size:.62rem;color:inherit!important; }

@media(max-width:1050px){
  .df-hero{min-height:500px;padding:30px}.df-hero-mark{font-size:9rem}.df-hero-title{font-size:clamp(2.6rem,5vw,4rem)}
  .df-features{gap:7px}.df-feature{padding:11px}.df-feature strong{font-size:.8rem}
}
@media(max-width:760px){
  .block-container{padding:1rem 1rem 3rem}.df-hero{min-height:430px;border-radius:22px;padding:25px}
  .df-hero-title{font-size:clamp(2.55rem,9vw,4rem)}.df-hero-mark{font-size:7rem;right:-2%;top:27%}
  .df-features{grid-template-columns:1fr;gap:7px}.df-feature{min-height:0;padding:10px 12px}.df-feature small{display:none}
  .df-quote{min-height:250px;padding:21px}.df-home-tile{min-height:96px}
}
@media(max-width:480px){
  .df-hero{padding:20px}.df-hero-copy{font-size:.9rem}.df-hero-mark{font-size:5.6rem;opacity:.12}
  [data-testid="stVerticalBlockBorderWrapper"]:has(.df-auth-kicker){padding:20px!important}
}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation-duration:.001ms!important;transition-duration:.001ms!important;scroll-behavior:auto!important}}
/* Neon training club: sharp lime signal, electric violet light and a technical grid. */
:root {
  --df-bg:#080b12; --df-bg2:#10131c; --df-panel:#151a25; --df-surface:#1b2330;
  --df-surface2:#283446; --df-line:#394352; --df-text:#f6f7f2; --df-muted:#a6b0bc;
  --df-lime:#d7ff35; --df-cyan:#60f0e0; --df-good:#75f0ad; --df-danger:#ff7883;
}
.stApp { background-color:#080b12; background-image:radial-gradient(ellipse at 78% 0%,rgba(83,85,255,.14),transparent 36%),radial-gradient(ellipse at 5% 75%,rgba(215,255,53,.055),transparent 30%),linear-gradient(rgba(255,255,255,.018) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.018) 1px,transparent 1px); background-size:auto,auto,40px 40px,40px 40px; }
.block-container { max-width:1480px; padding-top:1.1rem; }
[data-testid="stVerticalBlockBorderWrapper"] { background:linear-gradient(145deg,rgba(24,30,42,.96),rgba(14,18,27,.98))!important; border-color:rgba(117,132,151,.25)!important; border-radius:20px!important; box-shadow:0 18px 54px rgba(0,0,0,.28),inset 0 1px rgba(255,255,255,.025); }
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-nav-brand) { background:rgba(11,14,21,.88)!important; border-color:rgba(215,255,53,.24)!important; border-radius:18px!important; backdrop-filter:blur(16px); box-shadow:0 10px 34px rgba(0,0,0,.35),0 1px 0 rgba(215,255,53,.06) inset; }
.df-nav-brand { text-transform:uppercase; letter-spacing:-.08em; font-style:italic; }
.df-nav-brand .mark { border-radius:10px; box-shadow:0 0 24px rgba(215,255,53,.34); }
[class*="st-key-nav_"] button { border-color:transparent!important; background:transparent!important; color:#bdc5cf!important; font-weight:850!important; letter-spacing:.01em; }
[class*="st-key-nav_"] button:hover { background:rgba(255,255,255,.07)!important; color:white!important; }
[class*="st-key-nav_"] button[kind="primary"] { background:var(--df-lime)!important; color:#0b0e13!important; box-shadow:0 0 26px rgba(215,255,53,.2)!important; }
.df-overline,.df-today-label,.df-section-kicker { color:var(--df-lime)!important; letter-spacing:.2em!important; }
.df-greeting { font-size:clamp(2.25rem,4vw,3.4rem); font-weight:950; text-transform:uppercase; font-style:italic; letter-spacing:-.075em; }
.df-subline { font-size:.85rem; letter-spacing:.04em; }
.df-today-title { color:#f7f8f3; text-transform:uppercase; font-style:italic; font-size:clamp(2rem,3.3vw,3rem); }
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-today-card) { position:relative; overflow:hidden; background:linear-gradient(110deg,#1c2531 0%,#17212a 52%,#263116 100%)!important; border-color:rgba(215,255,53,.44)!important; box-shadow:0 20px 64px rgba(0,0,0,.32),0 0 38px rgba(215,255,53,.055)!important; }
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-today-card):after { content:""; position:absolute; pointer-events:none; width:240px;height:240px;right:-80px;top:-120px;border:1px solid rgba(215,255,53,.2);border-radius:50%;box-shadow:0 0 0 22px rgba(215,255,53,.025),0 0 0 48px rgba(215,255,53,.02); }
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-home-tile) { background:linear-gradient(150deg,#171d28,#10151e)!important; border-radius:19px!important; min-height:220px; transition:transform .2s ease,border-color .2s ease,box-shadow .2s ease; }
[data-testid="stVerticalBlockBorderWrapper"]:has(.df-home-tile):hover { transform:translateY(-4px); border-color:rgba(215,255,53,.65)!important; box-shadow:0 24px 54px rgba(0,0,0,.4),0 0 32px rgba(215,255,53,.08)!important; }
.df-home-icon { background:rgba(215,255,53,.1);border:1px solid rgba(215,255,53,.22); }
.df-home-title { text-transform:uppercase; font-style:italic; font-size:1.3rem; }
.df-home-helper { border-top-color:rgba(215,255,53,.2); }
.df-quote { background:radial-gradient(ellipse at 100% 0%,rgba(98,79,255,.28),transparent 55%),linear-gradient(150deg,#1a2030,#10151f)!important; border-color:rgba(138,127,255,.32)!important; }
.df-quote-title { color:#a9a0ff!important; }
.df-quote-mark { color:var(--df-lime)!important; }
.df-feature-heading { color:var(--df-lime)!important; text-transform:uppercase; }
.df-live-strip { display:flex;align-items:center;gap:10px;padding:10px 13px;margin:4px 0 18px;border:1px solid rgba(215,255,53,.2);border-radius:12px;background:linear-gradient(90deg,rgba(215,255,53,.085),rgba(14,18,27,.25));color:#cad2dc;font-size:.67rem;font-weight:900;letter-spacing:.14em; }
.df-live-dot { width:8px;height:8px;background:var(--df-lime);border-radius:50%;box-shadow:0 0 14px var(--df-lime);animation:df-pulse 1.8s ease-in-out infinite; }
.df-live-spacer { flex:1; }.df-live-tag { color:var(--df-lime); }
@keyframes df-pulse { 50% { opacity:.4; box-shadow:0 0 3px var(--df-lime); } }
.df-stat-grid { display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:0 0 22px; }
.df-stat { position:relative;overflow:hidden;border:1px solid rgba(133,150,170,.2);border-radius:15px;padding:14px 16px;background:linear-gradient(140deg,rgba(28,35,48,.95),rgba(17,22,31,.95)); }
.df-stat:after { content:"";position:absolute;width:74px;height:74px;right:-38px;top:-38px;border:1px solid rgba(215,255,53,.25);border-radius:50%;box-shadow:0 0 0 12px rgba(215,255,53,.025); }
.df-stat-label { color:#9da9b7;font-size:.62rem;font-weight:900;letter-spacing:.16em;text-transform:uppercase; }
.df-stat-value { color:#f6f7f2;font-size:1.45rem;font-weight:950;letter-spacing:-.055em;margin-top:6px; }
.df-stat-value span { color:var(--df-lime);font-size:.78rem;letter-spacing:0; }
.df-stat-foot { color:#7f8b99;font-size:.68rem;margin-top:2px; }
.stButton > button[kind="primary"],.stFormSubmitButton > button[kind="primary"] { background:var(--df-lime)!important;color:#10140b!important;box-shadow:0 0 25px rgba(215,255,53,.15)!important; }
.stButton > button,.stFormSubmitButton > button { border-radius:11px!important; }
@media(max-width:760px){.df-stat-grid{gap:6px}.df-stat{padding:11px 10px}.df-stat-value{font-size:1.12rem}.df-live-strip{letter-spacing:.07em}.df-live-tag{display:none}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

IST = ZoneInfo("Asia/Kolkata")
TODAY = datetime.now(IST).date()

GOALS = {
    "lose_fat": "Lose fat", "build_muscle": "Build muscle", "get_fit": "Get fit",
    "gain_strength": "Gain strength", "stay_active": "Stay active",
}
EXPERIENCE = {"beginner": "Beginner", "intermediate": "Intermediate", "advanced": "Advanced"}
THEMES = {"glacier": "Glacier Blue", "teal": "Deep Teal", "dark": "Dark", "light": "Light"}
SPLITS = {"push": "Push day", "pull": "Pull day", "legs": "Leg day", "upper": "Upper body", "lower": "Lower body", "full": "Full body", "rest": "Rest day"}

PLANS = {
    "push": {"label": "Push day", "muscles": "Chest · Shoulders · Triceps", "exercises": [
        ("Incline push-up", 3, "8–12", 60, "Keep your body in a straight line."),
        ("Dumbbell shoulder press", 3, "8–10", 75, "Use a comfortable weight and avoid arching your back."),
        ("Dumbbell chest press", 3, "10", 75, "Control the lowering phase."),
    ]},
    "pull": {"label": "Pull day", "muscles": "Back · Biceps", "exercises": [
        ("One-arm dumbbell row", 3, "10 each side", 60, "Keep your back neutral and pull toward your hip."),
        ("Lat pulldown", 3, "10–12", 75, "Pull smoothly; do not swing."),
        ("Dumbbell curl", 2, "10–12", 60, "Keep elbows close to your sides."),
    ]},
    "legs": {"label": "Leg day", "muscles": "Quads · Glutes · Hamstrings", "exercises": [
        ("Bodyweight squat", 3, "10–12", 60, "Use a comfortable depth and keep knees tracking over toes."),
        ("Reverse lunge", 2, "8 each side", 60, "Hold a stable support if balance is difficult."),
        ("Glute bridge", 3, "12", 45, "Pause briefly at the top."),
    ]},
    "upper": {"label": "Upper body", "muscles": "Chest · Back · Arms", "exercises": [
        ("Incline push-up", 3, "8–12", 60, "Choose an incline that lets you keep good form."),
        ("Seated cable row", 3, "10", 75, "Avoid leaning back to finish each rep."),
        ("Dumbbell lateral raise", 2, "12", 45, "Use light weights and controlled movement."),
    ]},
    "lower": {"label": "Lower body", "muscles": "Quads · Glutes · Calves", "exercises": [
        ("Goblet squat", 3, "10", 75, "Keep the weight close to your chest."),
        ("Romanian deadlift", 3, "10", 75, "Hinge at the hips and keep the weight close."),
        ("Calf raise", 2, "15", 45, "Move slowly through a comfortable range."),
    ]},
    "full": {"label": "Full body", "muscles": "Full body", "exercises": [
        ("Bodyweight squat", 3, "10", 60, "Keep a steady, controlled tempo."),
        ("Incline push-up", 3, "8–10", 60, "Keep your core engaged."),
        ("Dumbbell row", 3, "10 each side", 60, "Pull your elbow toward your hip."),
        ("Glute bridge", 2, "12", 45, "Avoid overextending your lower back."),
    ]},
    # Rest is a valid scheduled split too; dashboard and schedule views rely on it.
    "rest": {"label": "Rest day", "muscles": "Recovery", "exercises": []},
}

QUOTES = [
    "Progress begins when you decide to show up.",
    "You do not have to be extreme. Just consistent.",
    "Small steps every day add up to big change.",
    "Your only competition is who you were yesterday.",
    "The body achieves what the mind believes and the habits support.",
    "Discipline is choosing what you want most over what you want now.",
    "A stronger version of you is built one session at a time.",
    "Rest when you need to. Do not quit on yourself.",
    "Make the next rep count. Then do it again.",
    "You are allowed to be a work in progress.",
    "Consistency turns effort into momentum.",
    "Start where you are. Use what you have. Do what you can.",
    "Confidence grows every time you keep a promise to yourself.",
    "Some days the win is simply showing up.",
    "Keep going. Your future self is cheering for you.",
]

MENU = {
    "Breakfast": [("Idli with sambar", 330, "Veg"), ("Masala dosa", 420, "Veg"), ("Oats and banana", 310, "Veg"), ("Egg omelette with toast", 390, "Egg")],
    "Lunch": [("Rice, dal and curd", 620, "Veg"), ("Paneer pulao", 590, "Veg"), ("Chicken rice bowl", 680, "Non-veg"), ("Chapati with mixed veg", 520, "Veg")],
    "Dinner": [("Chapati and paneer curry", 560, "Veg"), ("Vegetable khichdi", 430, "Veg"), ("Grilled chicken and rice", 610, "Non-veg"), ("Dal rice and salad", 500, "Veg")],
    "Snacks": [("Apple and peanuts", 210, "Veg"), ("Greek yogurt", 140, "Veg"), ("Banana", 105, "Veg"), ("Protein shake", 180, "Veg")],
}


def init_app_database():
    try:
        is_postgres = init_database()
        st.session_state["db_is_postgres"] = is_postgres
        st.session_state["db_ready"] = True
    except Exception as exc:
        st.session_state["db_ready"] = False
        st.error("Could not connect to the database. Check DATABASE_URL in your Streamlit secrets.")
        with st.expander("Technical details"):
            st.code(str(exc))
        st.stop()


def current_user() -> dict | None:
    uid = st.session_state.get("user_id")
    if not uid:
        return None
    user = get_user(uid)
    if not user:
        st.session_state.pop("user_id", None)
        return None
    return user


def profile_for(user: dict) -> dict:
    p = dict(user.get("profile") or {})
    p.setdefault("goal", "get_fit")
    p.setdefault("experience", "beginner")
    p.setdefault("weekly_goal", 4)
    p.setdefault("schedule", ["push", "pull", "rest", "legs", "upper", "rest", "full"])
    p.setdefault("theme", "glacier")
    p.setdefault("can_help", True)
    p.setdefault("show_calories", True)
    p.setdefault("bio", "")
    return p


def user_name(user: dict) -> str:
    return user.get("display_name") or (user.get("profile") or {}).get("name") or "Athlete"


def add_notification(owner_id: str, message: str, category: str = "general"):
    create_record(owner_id, "notification", {"message": message, "category": category, "read": False, "created": datetime.now(IST).isoformat()})


def workout_rows(uid: str) -> list[dict]:
    return list_records(uid, "workout", newest_first=True, limit=200)


def meal_rows(uid: str) -> list[dict]:
    return list_records(uid, "meal", newest_first=True, limit=200)


def streak_count(rows: list[dict]) -> int:
    days = {str((r["payload"] or {}).get("workout_date", "")) for r in rows}
    days.discard("")
    cursor = TODAY
    if cursor.isoformat() not in days:
        cursor -= timedelta(days=1)
    count = 0
    while cursor.isoformat() in days:
        count += 1
        cursor -= timedelta(days=1)
    return count


def weekly_plan(profile: dict) -> list[tuple[date, str]]:
    schedule = list(profile.get("schedule") or ["push", "pull", "rest", "legs", "upper", "rest", "full"])
    schedule = (schedule + ["rest"] * 7)[:7]
    monday = TODAY - timedelta(days=TODAY.weekday())
    return [(monday + timedelta(days=i), schedule[i] if schedule[i] in SPLITS else "rest") for i in range(7)]


def save_profile(user: dict, profile: dict):
    name = str(profile.get("name", user_name(user))).strip()[:60]
    username = str(profile.get("username", user.get("username", ""))).strip().lower().lstrip("@")
    if len(name) < 2:
        raise ValueError("Name must contain at least two characters.")
    if not USERNAME_RE.fullmatch(username):
        raise ValueError("Username must be 3–20 characters: letters, numbers, underscore or dot.")
    save_user_profile(user["id"], name, username, profile)


def render_login():
    """Split-screen DailyFit sign-in. The form is inside a real Streamlit container,
    so no orphan HTML wrapper can create the blank rounded box above the form.
    """
    left, right = st.columns([1.08, .92], gap="large", vertical_alignment="center")
    with left:
        st.markdown("""
        <section class="df-hero">
          <div>
            <div class="df-logo">Daily<span>Fit</span></div>
            <div class="df-hero-mark">🏋️</div>
          </div>
          <div>
            <div class="df-eyebrow"><span class="df-dot"></span> YOUR FITNESS. YOUR PACE.</div>
            <div class="df-hero-title">Show up.<br>Push further.<br><em>Feel stronger.</em></div>
            <p class="df-hero-copy">Your training, nutrition and progress—together in one place. Build a routine that works for your life, then keep showing up for it.</p>
          </div>
          <div class="df-features">
            <div class="df-feature"><b>01 / TRAIN</b><strong>Workouts with purpose</strong><small>Make every session count</small></div>
            <div class="df-feature"><b>02 / FUEL</b><strong>Smarter daily choices</strong><small>Stay consistent with food</small></div>
            <div class="df-feature"><b>03 / GROW</b><strong>Progress you can see</strong><small>Celebrate every small win</small></div>
          </div>
        </section>
        """, unsafe_allow_html=True)
    with right:
        # Important: use a native Streamlit border container. Do not open an HTML
        # <div> here and close it after widgets; Streamlit renders each markdown call
        # independently, which caused the old empty rectangle.
        with st.container(border=True):
            st.markdown('<div class="df-auth-kicker">YOUR DAILYFIT ACCOUNT</div>', unsafe_allow_html=True)
            st.markdown("## Welcome to DailyFit")
            st.caption("Sign in or create your account to start building consistency.")
            login_tab, register_tab = st.tabs(["Sign in", "Create account"])
            with login_tab:
                with st.form("login_form", clear_on_submit=False):
                    email = st.text_input("Email address", placeholder="you@example.com", key="login_email")
                    password = st.text_input("Password", type="password", placeholder="Enter your password", key="login_password")
                    st.checkbox("Keep me signed in for this browser session", value=True,
                                help="Your Streamlit session stays signed in while this browser session is active.")
                    submitted = st.form_submit_button("Sign in  →", type="primary", use_container_width=True)
                if submitted:
                    user = authenticate_user(email, password)
                    if user:
                        st.session_state["user_id"] = user["id"]
                        st.session_state["active_page"] = "Workout"
                        st.session_state["workout_section"] = "Overview"
                        st.success("Welcome back!")
                        st.rerun()
                    st.error("Email or password is incorrect.")
            with register_tab:
                with st.form("register_form", clear_on_submit=True):
                    name = st.text_input("Full name", placeholder="Your name", max_chars=60)
                    email_new = st.text_input("Email address", placeholder="you@example.com", key="register_email")
                    pw_new = st.text_input("Password", type="password", placeholder="At least 8 characters", max_chars=128, key="register_password")
                    confirm = st.text_input("Confirm password", type="password", max_chars=128, key="register_confirm_password")
                    accepted = st.checkbox("I agree to use DailyFit respectfully and understand this is a fitness tracking tool.")
                    submitted_new = st.form_submit_button("Create account  →", type="primary", use_container_width=True)
                if submitted_new:
                    if pw_new != confirm:
                        st.error("The passwords do not match.")
                    elif not accepted:
                        st.error("Please accept the account terms to continue.")
                    else:
                        try:
                            user = register_user(name, email_new, pw_new)
                            st.session_state["user_id"] = user["id"]
                            st.session_state["active_page"] = "Workout"
                            st.session_state["workout_section"] = "Overview"
                            st.success("Your account has been created.")
                            st.rerun()
                        except ValueError as exc:
                            st.error(str(exc))
            st.markdown(
                '<div class="df-auth-note">Private email login · passwords are salted and hashed · no Google, Apple or Firebase sign-in.</div>',
                unsafe_allow_html=True,
            )

def render_header(user: dict) -> str:
    page = st.session_state.get("active_page", "Workout")
    with st.container(border=True):
        col_logo, col_w, col_f, col_s, col_t, col_bell, col_settings = st.columns(
            [1.55, 1.0, .92, .82, .88, .48, .48], gap="small", vertical_alignment="center"
        )
        with col_logo:
            st.markdown('<div class="df-nav-brand"><span class="mark">✦</span><span><span class="daily">Daily</span><span class="fit">Fit</span></span></div>', unsafe_allow_html=True)
        for col, label, icon in [
            (col_w, "Workout", "🏋️"), (col_f, "Friends", "🤝"),
            (col_s, "Shorts", "🎬"), (col_t, "Trainer", "🧑‍🏫")
        ]:
            with col:
                if st.button(f"{icon}  {label}", key=f"nav_{label}",
                             type="primary" if page == label else "secondary", use_container_width=True):
                    st.session_state["active_page"] = label
                    if label == "Workout":
                        st.session_state["workout_section"] = "Overview"
                    st.rerun()
        with col_bell:
            with st.popover("🔔"):
                st.markdown("### Notifications")
                items = list_records(user["id"], "notification", newest_first=True, limit=15)
                if not items:
                    st.caption("You're all caught up.")
                else:
                    for item in items:
                        p = item["payload"]
                        st.write(("🟡 " if not p.get("read") else "⚪ ") + str(p.get("message", "Update")))
                    if st.button("Mark all as read", key="mark_notifications", use_container_width=True):
                        for item in items:
                            if not item["payload"].get("read"):
                                payload = dict(item["payload"])
                                payload["read"] = True
                                update_record(item["id"], payload)
                        st.rerun()
        with col_settings:
            with st.popover("⚙"):
                st.markdown("### Settings")
                if st.button("👤 Account", key="settings_account", use_container_width=True):
                    st.session_state["active_page"] = "Account"
                    st.rerun()
                if st.button("💬 Support Centre", key="settings_support", use_container_width=True):
                    st.session_state["active_page"] = "Support Centre"
                    st.rerun()
                st.divider()
                if st.button("↪ Sign out", key="settings_signout", use_container_width=True):
                    st.session_state.clear()
                    st.rerun()
    return page

def render_motivation():
    if st_autorefresh:
        st_autorefresh(interval=8000, limit=None, key="dailyfit_quote_refresh")
    offset = int(st.session_state.get("quote_offset", 0))
    idx = (int(time.time() // 8) + offset) % len(QUOTES)
    st.markdown(f"""
      <div class="df-quote">
        <div><div class="df-card-label">DAILYFIT MINDSET</div><h3 style="margin:8px 0 0">A reminder for your journey</h3></div>
        <div><div class="df-quote-mark">“</div><div class="df-quote-text">{QUOTES[idx]}</div><div class="df-muted" style="font-size:.75rem">ONE THOUGHT AT A TIME · KEEP GOING</div></div>
        <div class="df-muted" style="font-size:.75rem">QUOTE {idx+1:02d} / {len(QUOTES):02d}</div>
      </div>
    """, unsafe_allow_html=True)
    prev_col, count_col, next_col = st.columns([1, 2, 1])
    with prev_col:
        if st.button("‹ Previous", key="quote_prev", use_container_width=True):
            st.session_state["quote_offset"] = offset - 1
            st.rerun()
    with count_col:
        st.caption(f"{idx+1:02d} / {len(QUOTES):02d} · changes every 8 seconds")
    with next_col:
        if st.button("Next ›", key="quote_next", use_container_width=True):
            st.session_state["quote_offset"] = offset + 1
            st.rerun()


def render_dashboard(user: dict):
    """Classic DailyFit dashboard: today card + three large feature cards + quotes.

    Keeps the original home-page hierarchy while using richer premium styling.
    All feature pages remain available from the navigation and dashboard tiles.
    """
    profile = profile_for(user)
    workouts = workout_rows(user["id"])
    meals = meal_rows(user["id"])
    schedule = weekly_plan(profile)
    today_split = next((split for day, split in schedule if day == TODAY), "rest")
    plan = PLANS.get(today_split) or PLANS["rest"]

    completed_dates = {
        str((r.get("payload") or {}).get("workout_date", ""))
        for r in workouts
        if (r.get("payload") or {}).get("workout_date")
    }
    weekly_count = sum(1 for day, _ in schedule if day.isoformat() in completed_dates)
    total_sets = sum(int((r.get("payload") or {}).get("sets_done", 0)) for r in workouts)
    streak = streak_count(workouts)
    today_kcal = sum(
        int((m.get("payload") or {}).get("calories", 0))
        for m in meals
        if (m.get("payload") or {}).get("meal_date") == TODAY.isoformat()
    )

    main_col, quote_col = st.columns([2.25, 1], gap="large")
    with main_col:
        hour = datetime.now(IST).hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
        first_name = html.escape(user_name(user).split()[0])
        st.markdown(
            f'<div class="df-dashboard-intro"><div class="df-overline">YOUR DAILY PULSE</div>'
            f'<div class="df-greeting">{greeting}, {first_name}</div>'
            f'<div class="df-subline">{TODAY.strftime("%A, %d %B")} &nbsp;·&nbsp; {GOALS.get(profile.get("goal"), "Get fit")}</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="df-live-strip"><i class="df-live-dot"></i><span>DAILYFIT TRAINING NETWORK</span>'
            '<span class="df-live-spacer"></span><span class="df-live-tag">● SYSTEM ONLINE</span></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="df-stat-grid">'
            f'<div class="df-stat"><div class="df-stat-label">STREAK</div><div class="df-stat-value">{streak} <span>DAYS</span></div><div class="df-stat-foot">Keep the signal alive</div></div>'
            f'<div class="df-stat"><div class="df-stat-label">THIS WEEK</div><div class="df-stat-value">{weekly_count} <span>/ {profile.get("weekly_goal", 4)} SESSIONS</span></div><div class="df-stat-foot">One session at a time</div></div>'
            f'<div class="df-stat"><div class="df-stat-label">TODAY FUEL</div><div class="df-stat-value">{today_kcal:,} <span>KCAL</span></div><div class="df-stat-foot">User logged estimate</div></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            left_today, right_today = st.columns([3.1, 1.15], vertical_alignment="center")
            with left_today:
                st.markdown('<div class="df-today-card"><div class="df-today-label">TODAY · YOUR NEXT SESSION</div>', unsafe_allow_html=True)
                if today_split == "rest":
                    st.markdown('<div class="df-today-title">Rest day</div><div class="df-today-copy">Recovery is part of training. Take the time you need.</div></div>', unsafe_allow_html=True)
                else:
                    minutes = round(sum(sets * (45 + rest_seconds) for _, sets, _, rest_seconds, _ in plan["exercises"]) / 60)
                    st.markdown(
                        f'<div class="df-today-title">{plan["label"]}</div>'
                        f'<div class="df-today-copy">{len(plan["exercises"])} exercises &nbsp;·&nbsp; about {minutes} min &nbsp;·&nbsp; {plan["muscles"]}</div></div>',
                        unsafe_allow_html=True,
                    )
            with right_today:
                action_label = "View schedule →" if today_split == "rest" else "Start workout →"
                if st.button(action_label, key="classic_dashboard_today_action", type="primary", use_container_width=True):
                    st.session_state["workout_section"] = "Scheduled Workouts"
                    st.rerun()

        st.markdown('<div class="df-feature-heading">YOUR DAILYFIT</div>', unsafe_allow_html=True)
        tiles = st.columns(3, gap="medium")
        tile_specs = [
            ("📅", "Scheduled Workouts", f"{weekly_count} of {profile.get('weekly_goal', 4)} sessions this week", "Scheduled Workouts", "Plan your next session"),
            ("🥗", "Diet", f"{today_kcal:,} estimated kcal logged today", "Diet", "Fuel your training"),
            ("📈", "Progress", f"{streak}-day streak · {total_sets} sets logged", "Progress", "Track your consistency"),
        ]
        for col, (icon, title, subtitle, destination, helper) in zip(tiles, tile_specs):
            with col:
                with st.container(border=True):
                    st.markdown(
                        f'<div class="df-home-tile"><div class="df-home-icon">{icon}</div>'
                        f'<div><div class="df-home-title">{title}</div>'
                        f'<div class="df-home-copy">{subtitle}</div>'
                        f'<div class="df-home-helper">{helper} <span>↗</span></div></div></div>',
                        unsafe_allow_html=True,
                    )
                    if st.button("Open section", key=f"classic_tile_{destination.lower().replace(' ', '_')}", use_container_width=True):
                        st.session_state["workout_section"] = destination
                        st.rerun()

    with quote_col:
        render_motivation()

def render_workout(user: dict):
    """Route Workout to the classic overview tiles or one of the three panels."""
    sections = {
        "Scheduled Workouts": render_schedule,
        "Diet": render_diet,
        "Progress": render_progress,
    }
    selected = st.session_state.get("workout_section", "Overview")
    if selected not in {"Overview", *sections.keys()}:
        selected = "Overview"
        st.session_state["workout_section"] = selected

    if selected == "Overview":
        render_dashboard(user)
        return

    back_col, title_col = st.columns([1.15, 4.85], vertical_alignment="center")
    with back_col:
        if st.button("← Workout overview", key="workout_overview_back", use_container_width=True):
            st.session_state["workout_section"] = "Overview"
            st.rerun()
    with title_col:
        st.markdown(f"### {selected}")
    sections[selected](user)


def render_schedule(user: dict):
    """Weekly workout plan with a live session timer, set checklist and manual log."""
    profile = profile_for(user)
    workouts = workout_rows(user["id"])
    st.markdown("## Scheduled Workouts")
    st.caption("Choose a day, review your exercises, and track each set as you train.")
    week = weekly_plan(profile)
    day_labels = [f"{d.strftime('%a %d')} · {SPLITS[s]}" for d, s in week]
    picked = st.selectbox("Choose a day", range(7), format_func=lambda i: day_labels[i], index=TODAY.weekday(), key="schedule_day_pick")
    selected_day, split = week[picked]
    plan = PLANS.get(split) or PLANS["rest"]

    if split == "rest":
        with st.container(border=True):
            st.markdown("### 😴 Recovery day")
            st.write("Rest is part of your training plan. Prioritise sleep, hydration and gentle movement if it feels good.")
    else:
        active = st.session_state.get("active_workout_session")
        session_matches = bool(active and active.get("workout_date") == selected_day.isoformat())
        if active and not session_matches:
            st.info(f"A {active.get('label', 'workout')} session is already running for {active.get('workout_date')}. Return to that date to continue or finish it.")
        elif not active:
            with st.container(border=True):
                a, b = st.columns([3, 1], vertical_alignment="center")
                with a:
                    st.markdown(f"### {plan['label']}")
                    st.caption(f"{plan['muscles']} · {len(plan['exercises'])} exercises")
                with b:
                    if st.button("▶ Start session", key=f"start_session_{selected_day}", type="primary", use_container_width=True):
                        st.session_state["active_workout_session"] = {
                            "workout_date": selected_day.isoformat(), "split": split, "label": plan["label"],
                            "started_at": time.time(), "paused_at": None, "paused_total": 0.0,
                            "rest_until": None, "rest_total": 0,
                        }
                        for i, exercise in enumerate(plan["exercises"]):
                            for j in range(exercise[1]):
                                st.session_state[f"session_set_{selected_day}_{i}_{j}"] = False
                        st.rerun()
        else:
            # A running workout: the timer updates automatically when the optional
            # Streamlit autorefresh component is installed (it is in requirements.txt).
            if st_autorefresh:
                st_autorefresh(interval=1000, limit=None, key="dailyfit_workout_timer")
            active = st.session_state["active_workout_session"]
            now = time.time()
            paused = active.get("paused_at") is not None
            effective_now = active["paused_at"] if paused else now
            elapsed = max(0, int(effective_now - active["started_at"] - active.get("paused_total", 0.0)))
            hh, rem = divmod(elapsed, 3600)
            mm, ss = divmod(rem, 60)
            with st.container(border=True):
                st.markdown(f"### {'⏸ Paused' if paused else '🔥 Session in progress'} · {active['label']}")
                st.markdown(f'<div class="df-session-clock">{hh:02d}:{mm:02d}:{ss:02d}</div>', unsafe_allow_html=True)
                st.caption(f"Training date: {active['workout_date']} · {plan['muscles']}")
                c1, c2, c3 = st.columns(3)
                with c1:
                    if st.button("▶ Resume" if paused else "Ⅱ Pause", key="session_pause_resume", use_container_width=True):
                        if paused:
                            active["paused_total"] = active.get("paused_total", 0.0) + now - active["paused_at"]
                            active["paused_at"] = None
                        else:
                            active["paused_at"] = now
                        st.session_state["active_workout_session"] = active
                        st.rerun()
                with c2:
                    if st.button("＋ 60s rest", key="session_rest_60", use_container_width=True):
                        active["rest_until"] = now + 60
                        active["rest_total"] = 60
                        st.session_state["active_workout_session"] = active
                        st.rerun()
                with c3:
                    if st.button("Discard session", key="session_discard", use_container_width=True):
                        st.session_state.pop("active_workout_session", None)
                        st.rerun()
                rest_until = active.get("rest_until")
                if rest_until and not paused:
                    rest_left = max(0, int(rest_until - now))
                    if rest_left:
                        st.info(f"Rest timer · {rest_left // 60:02d}:{rest_left % 60:02d} remaining")
                    else:
                        st.success("Rest finished. Ready for your next set? 💪")
                        active["rest_until"] = None
                        st.session_state["active_workout_session"] = active
            st.markdown("### Track your sets")
            set_total = 0
            set_done = 0
            for i, (exercise_name, sets, reps, rest_seconds, tip) in enumerate(plan["exercises"]):
                with st.container(border=True):
                    st.markdown(f"**{i+1:02d} · {exercise_name}**")
                    st.caption(f"{sets} sets · {reps} reps · {rest_seconds}s rest")
                    st.write(tip)
                    check_cols = st.columns(min(sets, 4))
                    for j in range(sets):
                        key = f"session_set_{selected_day}_{i}_{j}"
                        with check_cols[j % len(check_cols)]:
                            checked = st.checkbox(f"Set {j+1}", key=key, disabled=paused)
                        set_total += 1
                        set_done += int(bool(checked))
            st.progress(set_done / set_total if set_total else 0, text=f"{set_done} of {set_total} sets completed")
            if st.button("✓ Finish & save workout", key="finish_workout_session", type="primary", use_container_width=True):
                if set_done == 0:
                    st.warning("Tick at least one completed set before saving.")
                else:
                    saved_duration = max(0, int(time.time() - active["started_at"] - active.get("paused_total", 0.0) - ((time.time() - active["paused_at"]) if active.get("paused_at") else 0)))
                    create_record(user["id"], "workout", {
                        "workout_date": active["workout_date"], "split": split, "label": plan["label"],
                        "duration_seconds": saved_duration, "sets_done": set_done, "sets_total": set_total,
                        "exercises": [{"name": e[0], "sets_planned": e[1], "sets_done": sum(bool(st.session_state.get(f"session_set_{selected_day}_{i}_{j}", False)) for j in range(e[1])), "reps": e[2]} for i, e in enumerate(plan["exercises"])],
                    })
                    st.session_state.pop("active_workout_session", None)
                    st.success("Workout saved to your progress.")
                    st.rerun()

        with st.expander("Quick log without the timer"):
            with st.form(f"workout_form_{selected_day.isoformat()}"):
                done_counts = []
                for i, (name, sets, reps, rest, tip) in enumerate(plan["exercises"]):
                    st.markdown(f"**{i+1}. {name}**")
                    st.caption(f"{sets} sets · {reps} reps · {rest}s rest")
                    st.write(tip)
                    done_counts.append(st.number_input(f"Sets completed – {name}", min_value=0, max_value=sets, value=sets, key=f"quick_sets_{selected_day}_{i}"))
                duration = st.number_input("Workout duration (minutes)", min_value=1, max_value=360, value=35, key=f"quick_duration_{selected_day}")
                notes = st.text_input("Notes (optional)", max_chars=300, key=f"quick_notes_{selected_day}")
                submit = st.form_submit_button("Save quick log", type="primary", use_container_width=True)
            if submit:
                sets_done = sum(int(x) for x in done_counts)
                if sets_done == 0:
                    st.warning("Record at least one completed set.")
                else:
                    create_record(user["id"], "workout", {
                        "workout_date": selected_day.isoformat(), "split": split, "label": plan["label"],
                        "duration_seconds": int(duration) * 60, "sets_done": sets_done,
                        "sets_total": sum(e[1] for e in plan["exercises"]), "notes": notes,
                        "exercises": [{"name": e[0], "sets_planned": e[1], "sets_done": int(done_counts[i]), "reps": e[2]} for i, e in enumerate(plan["exercises"])],
                    })
                    st.success("Workout saved to your progress.")
                    st.rerun()

    with st.expander("Edit your weekly split"):
        options = list(SPLITS.keys())
        values = list(profile.get("schedule") or ["push", "pull", "rest", "legs", "upper", "rest", "full"])
        values = (values + ["rest"] * 7)[:7]
        with st.form("schedule_edit"):
            new_values = []
            cols = st.columns(4)
            for i in range(7):
                with cols[i % 4]:
                    new_values.append(st.selectbox((TODAY - timedelta(days=TODAY.weekday()) + timedelta(days=i)).strftime("%A"), options, index=options.index(values[i]), format_func=lambda v: SPLITS[v], key=f"schedule_{i}"))
            if st.form_submit_button("Save weekly schedule", type="primary"):
                profile["schedule"] = new_values
                save_profile(user, profile)
                st.success("Weekly schedule saved.")
                st.rerun()
    if workouts:
        st.markdown("### Recent sessions")
        for row in workouts[:5]:
            p = row["payload"]
            st.write(f"**{p.get('label','Workout')}** · {p.get('workout_date','')} · {int(p.get('duration_seconds',0)//60)} min · {p.get('sets_done',0)} sets")

def render_diet(user: dict):
    uid = user["id"]
    logs = meal_rows(uid)
    todays = [r for r in logs if r["payload"].get("meal_date") == TODAY.isoformat()]
    total_kcal = sum(int(r["payload"].get("calories", 0)) for r in todays)
    st.markdown("## Diet · Daily fuel")
    st.caption("Choose from the sample dining menu, log a custom meal, or add a meal photo with your own confirmed estimate.")
    a, b, c = st.columns(3)
    a.metric("Estimated calories", f"{total_kcal:,} kcal")
    b.metric("Meals logged today", len(todays))
    c.metric("Daily target", "Personalised estimate" if profile_for(user).get("weight_kg") else "Set in Account")

    menu_col, photo_col = st.columns([1.1, .9], gap="large")
    with menu_col:
        with st.container(border=True):
            st.markdown("### 🍽️ Sample dining menu")
            meal_type = st.radio("Meal", list(MENU.keys()), horizontal=True, key="menu_meal_type")
            menu_options = MENU[meal_type]
            picked = st.selectbox("Choose a dish", range(len(menu_options)), format_func=lambda i: f"{menu_options[i][0]} · ~{menu_options[i][1]} kcal · {menu_options[i][2]}")
            portion = st.number_input("Portions", min_value=.25, max_value=5.0, value=1.0, step=.25)
            if st.button("Log selected meal", key="log_menu_meal", type="primary", use_container_width=True):
                item, kcal, tag = menu_options[picked]
                create_record(uid, "meal", {"meal_date": TODAY.isoformat(), "meal_type": meal_type, "name": item,
                    "portion": portion, "calories": round(kcal * portion), "source": "sample_menu"})
                st.success(f"Logged {item}.")
                st.rerun()
        with st.expander("Log a custom meal"):
            with st.form("custom_meal"):
                name = st.text_input("Meal or food name", max_chars=80)
                kcal = st.number_input("Estimated calories", min_value=0, max_value=5000, value=0)
                cat = st.selectbox("Meal category", list(MENU.keys()))
                if st.form_submit_button("Save custom meal", type="primary"):
                    if not name.strip():
                        st.error("Enter a meal name.")
                    else:
                        create_record(uid, "meal", {"meal_date": TODAY.isoformat(), "meal_type": cat, "name": name.strip(),
                            "portion": 1, "calories": int(kcal), "source": "custom"})
                        st.success("Meal saved.")
                        st.rerun()
    with photo_col:
        with st.container(border=True):
            st.markdown("### 📷 Meal photo log")
            st.caption("Upload a meal photo, identify the food and confirm your own calorie estimate before saving.")
            photo = st.file_uploader("Meal photo", type=["png", "jpg", "jpeg", "webp"], key="meal_photo_upload")
            if photo:
                st.image(photo, caption="Photo ready to log", use_container_width=True)
            photo_name = st.text_input("What did you eat?", max_chars=80, key="photo_meal_name")
            photo_kcal = st.number_input("Your calorie estimate", min_value=0, max_value=5000, value=0, key="photo_meal_kcal")
            photo_cat = st.selectbox("Meal category", list(MENU.keys()), key="photo_meal_category")
            if st.button("Save photo meal", key="save_photo_meal", type="primary", use_container_width=True):
                if not photo:
                    st.warning("Choose a photo first.")
                elif not photo_name.strip():
                    st.warning("Enter the food name so you can find it in your log.")
                elif photo.size > 5 * 1024 * 1024:
                    st.error("For this free prototype, meal photos are limited to 5 MB.")
                else:
                    create_record(uid, "meal", {"meal_date": TODAY.isoformat(), "meal_type": photo_cat,
                        "name": photo_name.strip(), "portion": 1, "calories": int(photo_kcal), "source": "photo_log"},
                        media_data=photo.getvalue(), media_mimetype=photo.type or "image/jpeg")
                    st.success("Photo meal saved. Your estimate was recorded.")
                    st.rerun()
            st.caption("Note: this free build stores the photo and your confirmed estimate; it does not automatically identify food with AI.")

    st.markdown("### Today's log")
    if not todays:
        st.info("No meals logged yet today.")
    for row in todays:
        p = row["payload"]
        with st.container(border=True):
            col1, col2, col3 = st.columns([3, 1, .7], vertical_alignment="center")
            with col1:
                st.markdown(f"**{p.get('name')}**")
                st.caption(f"{p.get('meal_type')} · {p.get('portion',1)} portion(s) · {p.get('source','logged').replace('_',' ').title()}")
            with col2:
                st.metric("Estimate", f"~{p.get('calories',0)} kcal")
            with col3:
                if st.button("Remove", key=f"meal_del_{row['id']}"):
                    delete_record(row["id"], uid)
                    st.rerun()

def render_progress(user: dict):
    rows = workout_rows(user["id"])
    dates = {r["payload"].get("workout_date") for r in rows if r["payload"].get("workout_date")}
    week_start = TODAY - timedelta(days=TODAY.weekday())
    this_week = sum(1 for d in dates if d and date.fromisoformat(d) >= week_start)
    total_sets = sum(int(r["payload"].get("sets_done", 0)) for r in rows)
    total_minutes = sum(int(r["payload"].get("duration_seconds", 0)) for r in rows) // 60
    streak = streak_count(rows)
    st.markdown("## Progress")
    st.caption("Small, repeatable sessions turn into long-term progress. Here's your training story so far.")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Current streak", f"🔥 {streak} days")
    c2.metric("Workouts this week", this_week)
    c3.metric("Total sessions", len(rows))
    c4.metric("Training time", f"{total_minutes} min")

    # Two-week activity strip.
    st.markdown("### Your consistency")
    last_days = [TODAY - timedelta(days=i) for i in reversed(range(14))]
    count_by_day = {d: 0 for d in last_days}
    for row in rows:
        raw = (row.get("payload") or {}).get("workout_date")
        if raw:
            try:
                d = date.fromisoformat(str(raw))
                if d in count_by_day:
                    count_by_day[d] += 1
            except ValueError:
                pass
    cells = []
    for d in last_days:
        n = count_by_day[d]
        level = "active" if n else "quiet"
        cells.append(f'<div class="df-activity-cell {level}" title="{d.strftime("%d %b")}: {n} workout(s)"><b>{d.strftime("%d")}</b><small>{d.strftime("%a")}</small></div>')
    st.markdown('<div class="df-activity-grid">' + "".join(cells) + '</div>', unsafe_allow_html=True)
    if total_sets:
        st.caption(f"{total_sets} sets logged across {len(rows)} saved sessions.")
    st.markdown("### Recent activity")
    if not rows:
        st.info("Complete your first workout to start building your progress history.")
    else:
        for row in rows[:20]:
            p = row["payload"]
            with st.container(border=True):
                x, y = st.columns([3, 1], vertical_alignment="center")
                x.markdown(f"**{p.get('label','Workout')}**")
                x.caption(f"{p.get('workout_date','')} · {int(p.get('duration_seconds',0)//60)} minutes · {p.get('sets_done',0)} sets")
                if y.button("Delete", key=f"workout_del_{row['id']}"):
                    delete_record(row["id"], user["id"])
                    st.rerun()

def render_friends(user: dict):
    uid = user["id"]
    st.markdown("## Friends & challenges")
    tab_f, tab_c = st.tabs(["Friends", "Challenges"])
    with tab_f:
        with st.container(border=True):
            st.markdown("### Find DailyFit members")
            search = st.text_input("Search by username or name", placeholder="Search people…", key="friend_search")
            if search.strip():
                matches = [u for u in list_users(search, 20) if u["id"] != uid and not (u.get("profile") or {}).get("is_private", False)]
                if not matches: st.caption("No matching members found.")
                for other in matches:
                    c1, c2 = st.columns([3, 1], vertical_alignment="center")
                    c1.write(f"**{user_name(other)}**  ·  @{other['username']}")
                    existing = list_records(uid, "friendship", limit=500)
                    is_friend = any(r["payload"].get("other_id") == other["id"] for r in existing)
                    pending = any(r["payload"].get("target_id") == other["id"] and r["payload"].get("status") == "pending" for r in list_records(uid, "friend_request", limit=500))
                    with c2:
                        if is_friend: st.button("Friends ✓", key=f"fri_done_{other['id']}", disabled=True, use_container_width=True)
                        elif pending: st.button("Pending", key=f"fri_pending_{other['id']}", disabled=True, use_container_width=True)
                        elif st.button("Add", key=f"fri_add_{other['id']}", type="primary", use_container_width=True):
                            rid = create_record(uid, "friend_request", {"target_id": other["id"], "target_name": user_name(other), "status": "pending"})
                            add_notification(other["id"], f"{user_name(user)} sent you a friend request.", "friend")
                            st.success("Friend request sent."); st.rerun()
        requests = list_records(kind="friend_request", newest_first=True, limit=300)
        incoming = [r for r in requests if r["payload"].get("target_id") == uid and r["payload"].get("status") == "pending"]
        outgoing = [r for r in list_records(uid, "friend_request", newest_first=True) if r["payload"].get("status") == "pending"]
        st.markdown("### Incoming requests")
        if not incoming: st.caption("No incoming requests.")
        for req in incoming:
            requester = get_user(req["owner_id"])
            if not requester: continue
            a, b, c = st.columns([3, 1, 1], vertical_alignment="center")
            a.write(f"**{user_name(requester)}** · @{requester['username']}")
            if b.button("Accept", key=f"accept_{req['id']}", type="primary"):
                payload = dict(req["payload"]); payload["status"] = "accepted"
                update_record(req["id"], payload)
                create_record(uid, "friendship", {"other_id": requester["id"], "username": requester["username"]}, record_key=requester["id"])
                create_record(requester["id"], "friendship", {"other_id": uid, "username": user["username"]}, record_key=uid)
                add_notification(requester["id"], f"{user_name(user)} accepted your friend request.", "friend")
                st.success("You are now friends."); st.rerun()
            if c.button("Decline", key=f"decline_{req['id']}"):
                payload = dict(req["payload"]); payload["status"] = "declined"; update_record(req["id"], payload); st.rerun()
        st.markdown("### Your friends")
        friends = list_records(uid, "friendship", limit=100)
        if not friends: st.caption("Add a friend to start training together.")
        for row in friends:
            other = get_user(row["payload"].get("other_id", ""))
            if other: st.write(f"🤝 **{user_name(other)}** · @{other['username']}")
    with tab_c:
        st.markdown("### Create a challenge")
        with st.form("create_challenge"):
            title = st.text_input("Challenge name", value="Consistency challenge", max_chars=60)
            target = st.number_input("Target workouts", min_value=1, max_value=30, value=3)
            duration = st.number_input("Duration (days)", min_value=1, max_value=60, value=7)
            create = st.form_submit_button("Create challenge", type="primary")
        if create:
            import secrets
            code = secrets.token_hex(3).upper()
            create_record(uid, "challenge", {"code": code, "title": title.strip() or "DailyFit challenge", "target": int(target),
                                              "days": int(duration), "start": TODAY.isoformat(),
                                              "end": (TODAY + timedelta(days=int(duration)-1)).isoformat(), "members": [uid]})
            st.success(f"Challenge created. Invite code: {code}")
        with st.form("join_challenge"):
            code_in = st.text_input("Join using invite code", max_chars=12).strip().upper()
            join = st.form_submit_button("Join challenge")
        if join:
            all_challenges = list_records(kind="challenge", newest_first=True, limit=200)
            match = next((r for r in all_challenges if r["payload"].get("code", "").upper() == code_in), None)
            if not match: st.error("Challenge code not found.")
            else:
                join_rows = list_records(uid, "challenge_join", limit=200)
                already = any(r["payload"].get("challenge_id") == match["id"] for r in join_rows)
                if uid == match["owner_id"] or already: st.info("You're already in this challenge.")
                else:
                    create_record(uid, "challenge_join", {"challenge_id": match["id"], "code": code_in}, record_key=str(match["id"]))
                    st.success("Joined the challenge."); st.rerun()
        st.markdown("### Available challenges")
        for ch in list_records(kind="challenge", newest_first=True, limit=30):
            p = ch["payload"]
            members = set(p.get("members", [ch["owner_id"]]))
            members.update(r["owner_id"] for r in list_records(kind="challenge_join", limit=500) if r["payload"].get("challenge_id") == ch["id"])
            owner = get_user(ch["owner_id"])
            with st.container(border=True):
                st.markdown(f"**{p.get('title','Challenge')}** · {len(members)} member(s)")
                st.caption(f"Target: {p.get('target',3)} workouts · Ends {p.get('end','')}")
                if uid in members: st.success("Joined")


def render_shorts(user: dict):
    uid = user["id"]
    st.markdown("## Shorts")
    st.caption("Form tips, personal records and gym moments from DailyFit members. Videos display in a portrait 9:15 frame.")
    with st.expander("＋ Post a Short", expanded=False):
        with st.form("short_post", clear_on_submit=True):
            caption = st.text_input("Caption", placeholder="Share a form tip or gym moment…", max_chars=180)
            uploaded = st.file_uploader("Upload a short video (MP4, MOV or WebM; up to 5 MB)", type=["mp4", "mov", "webm"])
            video_url = st.text_input("Or paste a YouTube Short / MP4 URL", placeholder="https://…")
            posted = st.form_submit_button("Post Short", type="primary")
        if posted:
            if not uploaded and not video_url.strip():
                st.error("Choose a video or paste a video URL first.")
            elif uploaded and uploaded.size > 5 * 1024 * 1024:
                st.error("For this free prototype, uploaded videos are limited to 5 MB.")
            elif video_url.strip() and not video_url.strip().startswith(("https://", "http://")):
                st.error("Video URLs must start with https:// or http://.")
            else:
                raw = uploaded.getvalue() if uploaded else None
                create_record(uid, "short", {
                    "caption": caption.strip(), "author": user["username"], "likes": [],
                    "created": datetime.now(IST).isoformat(), "video_url": video_url.strip() if not uploaded else "",
                }, media_data=raw, media_mimetype=(uploaded.type or "video/mp4") if uploaded else None)
                st.success("Your Short was posted.")
                st.rerun()

    shorts = list_records(kind="short", newest_first=True, limit=12, include_media=True)
    if not shorts:
        with st.container(border=True):
            st.markdown("### 🎬 Your Shorts feed starts here")
            st.caption("Post a form tip, a personal record or a look at your gym setup.")
    for short in shorts:
        p = short["payload"] or {}
        with st.container(border=True):
            author = get_user(short["owner_id"])
            top, meta = st.columns([3, 1], vertical_alignment="center")
            top.markdown(f"**@{(author or {}).get('username','dailyfit')}**")
            meta.caption("DailyFit Short")
            if short.get("media_data"):
                st.video(short["media_data"], format=short.get("media_mimetype") or "video/mp4")
            elif p.get("video_url"):
                st.video(p["video_url"])
            st.write(p.get("caption", ""))
            likes = list(p.get("likes", []))
            c1, c2, c3 = st.columns([1, 1, 1])
            with c1:
                if st.button(("❤️ Liked" if uid in likes else "🤍 Like"), key=f"short_like_{short['id']}"):
                    if uid in likes:
                        likes.remove(uid)
                    else:
                        likes.append(uid)
                    p["likes"] = likes
                    update_record(short["id"], p)
                    st.rerun()
            with c2:
                st.caption(f"{len(likes)} likes")
            with c3:
                if short["owner_id"] == uid:
                    if st.button("Delete", key=f"short_delete_{short['id']}"):
                        delete_record(short["id"], uid)
                        st.rerun()
                else:
                    with st.popover("Report"):
                        reason = st.selectbox("Reason", ["Inappropriate content", "Spam", "Unsafe fitness advice", "Other"], key=f"short_report_reason_{short['id']}")
                        if st.button("Submit report", key=f"short_report_{short['id']}", type="primary"):
                            create_record(uid, "short_report", {"short_id": short["id"], "reason": reason, "created": datetime.now(IST).isoformat()})
                            st.success("Report submitted. Thank you.")

def render_trainer(user: dict):
    uid = user["id"]
    st.markdown("## Trainer & gym buddy")
    st.caption("Ask another DailyFit member to meet you at the gym and help you get started.")
    a, b = st.columns(2, gap="large")
    with a:
        with st.container(border=True):
            st.markdown("### Ask for a gym buddy")
            with st.form("trainer_request"):
                gym = st.selectbox("Gym", ["RACE", "SPORTX", "WORKSTATION"])
                meet_date = st.date_input("Date", min_value=TODAY, max_value=TODAY + timedelta(days=14), value=TODAY)
                meet_time = st.time_input("Time")
                focus = st.selectbox("What do you want to train?", ["Push", "Pull", "Legs", "Full body", "Beginner orientation", "General"])
                note = st.text_input("Note (optional)", max_chars=160)
                send = st.form_submit_button("Send request", type="primary", use_container_width=True)
            if send:
                row_id = create_record(uid, "trainer_request", {"gym": gym, "meet_date": meet_date.isoformat(),
                    "meet_time": meet_time.strftime("%H:%M"), "focus": focus, "note": note.strip(), "status": "waiting", "helper_id": None})
                for other in list_users(limit=300):
                    if other["id"] != uid and (other.get("profile") or {}).get("can_help", True):
                        add_notification(other["id"], f"{user_name(user)} is looking for a gym buddy at {gym}.", "trainer")
                st.success("Your request has been shared with DailyFit members."); st.rerun()
    with b:
        st.markdown("### Requests for help")
        all_requests = list_records(kind="trainer_request", newest_first=True, limit=100)
        open_reqs = [r for r in all_requests if r["payload"].get("status") == "waiting" and r["owner_id"] != uid]
        if not open_reqs: st.caption("No open requests right now.")
        for req in open_reqs:
            p = req["payload"]
            requester = get_user(req["owner_id"])
            with st.container(border=True):
                st.markdown(f"**{user_name(requester) if requester else 'DailyFit member'}** · {p.get('gym')}")
                st.caption(f"{p.get('meet_date')} · {p.get('meet_time')} · {p.get('focus')}")
                if p.get("note"): st.write(p["note"])
                if st.button("I can help", key=f"help_{req['id']}", type="primary"):
                    p["status"] = "matched"; p["helper_id"] = uid; update_record(req["id"], p)
                    add_notification(req["owner_id"], f"{user_name(user)} accepted your gym-buddy request.", "trainer")
                    st.success("Request accepted."); st.rerun()
    st.markdown("### Your requests")
    mine = list_records(uid, "trainer_request", newest_first=True, limit=30)
    if not mine: st.caption("You haven't sent a request yet.")
    for req in mine:
        p = req["payload"]
        st.write(f"**{p.get('gym')}** · {p.get('meet_date')} · {p.get('meet_time')} · {p.get('status')}")


def render_account(user: dict):
    profile = profile_for(user)
    st.markdown("## Account settings")
    st.caption("Manage your DailyFit profile and preferences.")
    with st.form("profile_settings"):
        name = st.text_input("Full name", value=user_name(user), max_chars=60)
        username = st.text_input("Username", value=user["username"], max_chars=20)
        bio = st.text_area("Bio", value=profile.get("bio", ""), max_chars=150)
        goal = st.selectbox("Fitness goal", list(GOALS), format_func=lambda x: GOALS[x], index=list(GOALS).index(profile.get("goal", "get_fit")))
        experience = st.selectbox("Experience", list(EXPERIENCE), format_func=lambda x: EXPERIENCE[x], index=list(EXPERIENCE).index(profile.get("experience", "beginner")))
        height = st.number_input("Height (cm)", min_value=0.0, max_value=250.0, value=float(profile.get("height_cm") or 0), step=0.5)
        weight = st.number_input("Weight (kg)", min_value=0.0, max_value=300.0, value=float(profile.get("weight_kg") or 0), step=0.5)
        weekly_goal = st.slider("Weekly workout goal", 1, 7, int(profile.get("weekly_goal", 4)))
        theme = st.selectbox("Theme", list(THEMES), format_func=lambda x: THEMES[x], index=list(THEMES).index(profile.get("theme", "glacier")))
        can_help = st.checkbox("I can help beginners at the gym", value=bool(profile.get("can_help", True)))
        show_calories = st.checkbox("Show estimated calorie totals", value=bool(profile.get("show_calories", True)))
        save = st.form_submit_button("Save profile", type="primary")
    if save:
        profile.update({"name": name, "username": username, "bio": bio, "goal": goal, "experience": experience,
                        "height_cm": height or None, "weight_kg": weight or None, "weekly_goal": weekly_goal,
                        "theme": theme, "can_help": can_help, "show_calories": show_calories})
        try:
            save_profile(user, profile); st.success("Profile saved."); st.rerun()
        except ValueError as exc: st.error(str(exc))
        except IntegrityError: st.error("That username is already taken.")
    with st.expander("Change password"):
        with st.form("change_password"):
            old = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password")
            confirm = st.text_input("Confirm new password", type="password")
            change = st.form_submit_button("Update password")
        if change:
            if new != confirm: st.error("New passwords do not match.")
            else:
                try: change_password(user["id"], old, new); st.success("Password updated.")
                except ValueError as exc: st.error(str(exc))
    with st.expander("Delete my account", expanded=False):
        st.warning("This permanently deletes your account and your DailyFit records.")
        with st.form("delete_account"):
            confirm_pw = st.text_input("Enter your password to confirm", type="password")
            delete = st.form_submit_button("Permanently delete account")
        if delete:
            try:
                delete_user(user["id"], confirm_pw)
                st.session_state.clear(); st.success("Account deleted."); st.rerun()
            except ValueError as exc: st.error(str(exc))


def render_support(user: dict):
    st.markdown("## Support Centre")
    st.caption("Find answers or send feedback to the DailyFit team.")
    faqs = [
        ("How do I save a workout?", "Open Workout → Scheduled Workouts, record the sets you completed, and choose Save completed workout."),
        ("Can I change my weekly schedule?", "Open Workout → Scheduled Workouts and expand Edit your weekly split."),
        ("Are calories exact?", "No. Menu calorie values are estimates and vary with ingredients and portions."),
        ("How do I change my password?", "Open Settings → Account → Change password."),
        ("Is my data private?", "Your profile, meals and workouts are scoped to your account. Public Shorts and open Trainer requests are visible to other DailyFit members."),
    ]
    for q, a in faqs:
        with st.expander(q): st.write(a)
    with st.form("support_feedback"):
        category = st.selectbox("Topic", ["Bug report", "Feature request", "Account help", "General feedback"])
        message = st.text_area("How can we help?", max_chars=1500)
        send = st.form_submit_button("Send feedback", type="primary")
    if send:
        if len(message.strip()) < 8: st.error("Please provide a little more detail.")
        else:
            create_record(user["id"], "support", {"category": category, "message": message.strip(), "created": datetime.now(IST).isoformat()})
            st.success("Thanks. Your feedback has been saved.")


def main():
    is_postgres = init_database()
    if not is_postgres:
        st.sidebar.info("Local SQLite mode. For public Streamlit deployment, configure DATABASE_URL in Streamlit Secrets so data persists in Supabase PostgreSQL.")
    if "user_id" not in st.session_state:
        render_login()
        return
    user = current_user()
    if not user:
        render_login()
        return
    page = render_header(user)
    st.markdown("<div style='height:5px'></div>", unsafe_allow_html=True)
    if page == "Workout": render_workout(user)
    elif page == "Friends": render_friends(user)
    elif page == "Shorts": render_shorts(user)
    elif page == "Trainer": render_trainer(user)
    elif page == "Account": render_account(user)
    elif page == "Support Centre": render_support(user)
    else: render_workout(user)


if __name__ == "__main__":
    main()
