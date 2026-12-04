# Streamlit app: scouting the Sun Conference for New College men's soccer
# Run with: streamlit run app.py
import base64  # built-in: turns the logo file into text so it can go inside the page header
import importlib.util  # built-in: checks if a package is installed without loading it
import os  # built-in: used to check if a logo file exists

# Altair is the chart library that comes with Streamlit. It's like matplotlib, but the
# charts are interactive: you can hover a bar or a dot to see the exact number.
import altair as alt
import pandas as pd
import streamlit as st

import eda
import schedule as sch
import scouting as sc

st.set_page_config(page_title="NCF Soccer Scouting", page_icon="⚽", layout="wide")

# New College Mighty Banyans colors (navy and gold, from the banyan logo)
NAVY = "#0c2340"
GOLD = "#b39b5a"
# short names so the opponent buttons fit in one row
SHORT_NAMES = {"ncf": "New College", "keiser": "Keiser", "stthomas": "St. Thomas", "scad": "SCAD",
               "southeastern": "SEU", "fmu": "FMU", "webber": "Webber", "avemaria": "Ave Maria",
               "warner": "Warner"}
US_COLOR = NAVY           # New College in every chart
THEM_COLOR = "#e4572e"    # opponent orange
OTHER_COLOR = "#c9ced6"   # everyone else gray
RESULT_COLORS = alt.Scale(domain=["Win", "Tie", "Loss"], range=["#2e9e5b", "#9aa3ad", "#d64545"])

# readable names for the raw game columns
GAME_LABELS = {
    "date": "Date", "season": "Season", "home_away": "Where", "result": "Result",
    "opponent": "Opponent", "team_name": "Team",
    "goals_for": "Goals scored", "goals_against": "Goals allowed",
    "shots_for": "Shots", "shots_against": "Shots allowed",
    "sog_for": "Shots on target", "sog_against": "Shots on target allowed",
    "corners_for": "Corners", "corners_against": "Corners allowed",
    "yellows_for": "Yellow cards", "yellows_against": "Opponent yellow cards",
    "conference_game": "Conference game", "goal_diff": "Goal difference",
}


# @st.cache_data = "remember the result": load the CSVs once instead of on every click
@st.cache_data
def get_data():
    return eda.load_games(), eda.load_players(), eda.load_goals(), eda.load_rosters()


# @st.cache_resource = same idea for big objects like the AI model (load it only once)
@st.cache_resource
def get_llm():
    # load the language model once and keep it in memory
    import llm
    return llm.load_model()


# ttl = "time to live": keep the schedule for 6 hours, then check the website again.
# That way new results show up on their own, without hitting the site on every click.
@st.cache_data(ttl=6 * 60 * 60, show_spinner="Checking gomightybanyans.com for the schedule...")
def get_schedule(season):
    return sch.load_schedule(season)


# remember this one too, since it takes a few seconds
@st.cache_data
def get_backtest(games, half_life):
    # slow (it rebuilds the model for every game), so only run it once
    return sc.backtest(games, half_life=half_life)


@st.cache_data
def logo_src(team):
    # a conference team's logo as text the page can show without a separate file ("" if we don't have it)
    path = f"assets/logos/{team}.png"
    if not team or not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        data = f.read()
    kind = "webp" if data[:4] == b"RIFF" else "png"  # the files are really WebP pictures
    return f"data:image/{kind};base64,{base64.b64encode(data).decode()}"


def logo_html(opp_key, url, name, size=44):
    # our saved logo for conference teams, the website's logo for everyone else,
    # and a circle with the school's initials if there is no logo at all
    src = logo_src(opp_key) if isinstance(opp_key, str) else ""
    if not src and isinstance(url, str) and url:
        src = url
    if src:
        return f'<img class="team-logo" src="{src}" style="width:{size}px;height:{size}px">'
    words = [w for w in str(name).replace("(", "").split() if w[0].isupper()]
    initials = "".join(w[0] for w in words[:2]) or "?"
    return f'<div class="team-initials" style="width:{size}px;height:{size}px">{initials}</div>'


try:
    games, players, goals, rosters = get_data()
except FileNotFoundError:
    st.error("Data files not found. Run `python scraper.py`, `python boxscores.py`, `python weather.py` "
             "and then `python clean.py` first.")
    st.stop()

name_to_key = {v: k for k, v in eda.TEAM_NAMES.items()}

# ---------- sidebar ----------
st.sidebar.title("⚙️ Settings")
# the app is always from New College's side (the other 8 teams are the opponents)
us = "ncf"
our_name = eda.TEAM_NAMES[us]
seasons = sorted(games["season"].unique())
picked = st.sidebar.multiselect("Seasons to learn from", seasons, default=[2025, 2026],
                                help="Recent seasons show current form. Add more seasons for a bigger sample.")
conf_only = st.sidebar.toggle("Conference games only", value=True,
                              help="Conference games are the fairest comparison: every team plays the same opponents.")
recent = st.sidebar.toggle("Count recent games more", value=True,
                           help="A game from a year ago counts half as much as one from this week.")
half_life = 365 if recent else None
st.sidebar.caption("New College joined the Sun Conference in 2024 (2023 was friendlies). "
                   "2026 is the current season.")

if not picked:
    st.warning("Pick at least one season in the sidebar.")
    st.stop()

g = sc.pick_games(games, picked, conf_only)
prof = sc.team_profile(g, half_life)
if us not in prof.index:
    st.warning(f"{our_name} has no games for these settings. Try other seasons or turn off 'Conference games only'.")
    st.stop()

# ---------- header ----------
# a navy banner with the banyan logo, like the Mighty Banyans website
header_logo = ""
if os.path.exists("assets/logos/ncf.png"):
    with open("assets/logos/ncf.png", "rb") as f:
        header_logo = f'<img src="data:image/webp;base64,{base64.b64encode(f.read()).decode()}" height="64">'
st.markdown(f"""
<div style="background:{NAVY}; border-bottom:5px solid {GOLD}; border-radius:10px;
            padding:14px 22px; display:flex; align-items:center; gap:18px; margin-bottom:8px;">
  {header_logo}
  <div>
    <div style="color:{GOLD}; font-size:0.85rem; font-weight:700; letter-spacing:2px;">MIGHTY BANYANS MEN'S SOCCER</div>
    <div style="color:white; font-size:1.9rem; font-weight:800; line-height:1.2;">Sun Conference Scouting</div>
    <div style="color:#d9d2bd; font-size:0.9rem;">How likely {our_name} is to win, what the opponent is good at,
      and how to play them. Built from 600+ games scraped from the 9 conference schools' websites (2023 to 2026).</div>
  </div>
</div>""", unsafe_allow_html=True)

# ---------- look and feel ----------
# CSS = the styling language of web pages. Streamlit lets us add our own, so the app looks like
# a Mighty Banyans page instead of a plain report: rounded cards, soft shadows, a hover effect,
# navy and gold everywhere. Each rule says "elements like this" { "look like this" }.
st.markdown(f"""<style>
/* tabs: bigger, with a gold bar under the one that's open */
/* Streamlit's number boxes and bordered boxes become white cards that lift when you hover them */
[data-testid="stMetric"] {{ background: white; border: 1px solid #ece6d6; border-top: 4px solid {GOLD};
  border-radius: 12px; padding: 12px 16px; box-shadow: 0 2px 8px rgba(12,35,64,.06); transition: all .2s; }}
[data-testid="stMetric"]:hover {{ transform: translateY(-2px); box-shadow: 0 8px 20px rgba(12,35,64,.12); }}
[data-testid="stMetricValue"] {{ font-weight: 800; }}
.stButton button {{ border-radius: 10px; font-weight: 700; transition: all .15s; }}
.stButton button:hover {{ transform: translateY(-1px); box-shadow: 0 4px 12px rgba(12,35,64,.18); }}
h2, h3 {{ letter-spacing: -0.3px; }}

/* schedule: the four number tiles */
.stat-row {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 6px 0 4px; }}
.stat-tile {{ background: white; border: 1px solid #ece6d6; border-radius: 14px; padding: 14px 16px;
  box-shadow: 0 2px 8px rgba(12,35,64,.06); position: relative; overflow: hidden; transition: all .2s; }}
.stat-tile:before {{ content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 5px; background: {GOLD}; }}
.stat-tile:hover {{ transform: translateY(-2px); box-shadow: 0 8px 20px rgba(12,35,64,.12); }}
.stat-label {{ font-size: .78rem; font-weight: 700; letter-spacing: 1px; text-transform: uppercase; color: #8a7a4c; }}
.stat-value {{ font-size: 2rem; font-weight: 800; color: {NAVY}; line-height: 1.15; }}
.stat-sub {{ font-size: .78rem; color: #7b8794; }}
@media (max-width: 700px) {{ .stat-row {{ grid-template-columns: repeat(2, 1fr); }} }}

/* schedule: the game cards */
.month {{ font-size: .8rem; font-weight: 800; letter-spacing: 2px; text-transform: uppercase; color: #8a7a4c;
  margin: 18px 0 6px; border-bottom: 1px solid #ece6d6; padding-bottom: 4px; }}
.game-card {{ display: flex; align-items: center; gap: 14px; background: white; border: 1px solid #ece6d6;
  border-radius: 14px; padding: 10px 14px; margin-bottom: 8px; box-shadow: 0 1px 4px rgba(12,35,64,.05);
  transition: all .18s; }}
.game-card:hover {{ transform: translateX(4px); border-color: {GOLD}; box-shadow: 0 8px 22px rgba(12,35,64,.12); }}
.date-block {{ min-width: 52px; text-align: center; background: {NAVY}; color: white; border-radius: 10px;
  padding: 5px 4px; line-height: 1.05; }}
.date-block .dm {{ font-size: .65rem; font-weight: 700; color: {GOLD}; letter-spacing: 1px; }}
.date-block .dd {{ font-size: 1.35rem; font-weight: 800; }}
.date-block .dw {{ font-size: .65rem; opacity: .8; }}
.team-logo {{ object-fit: contain; flex-shrink: 0; }}
.team-initials {{ border-radius: 50%; background: #f5f1e6; color: {NAVY}; font-weight: 800; display: flex;
  align-items: center; justify-content: center; flex-shrink: 0; font-size: .85rem; border: 2px solid #ece6d6; }}
.game-main {{ flex: 1; min-width: 0; }}
.game-opp {{ font-weight: 700; font-size: 1.02rem; color: {NAVY}; }}
.game-opp .where {{ color: #8a7a4c; font-weight: 600; font-size: .85rem; }}
.game-tags {{ margin-top: 3px; display: flex; gap: 6px; flex-wrap: wrap; }}
.tag {{ font-size: .7rem; font-weight: 700; padding: 2px 8px; border-radius: 999px; background: #eef1f5; color: #52606d; }}
.tag-home {{ background: #e3ecf7; color: {NAVY}; }}
.tag-away {{ background: #f3ece0; color: #7a5b1f; }}
.tag-conf {{ background: {GOLD}; color: white; }}
.tag-chance {{ background: #e6f4ec; color: #1f7a45; }}
.game-sub {{ font-size: .78rem; color: #7b8794; margin-top: 3px; }}
.badge {{ min-width: 78px; text-align: center; font-weight: 800; font-size: 1.05rem; border-radius: 10px;
  padding: 8px 10px; color: white; }}
.badge span {{ display: inline-block; margin-right: 6px; opacity: .85; }}
.badge-W {{ background: linear-gradient(135deg, #34b36a, #23874c); }}
.badge-T {{ background: linear-gradient(135deg, #a7afb8, #848d97); }}
.badge-L {{ background: linear-gradient(135deg, #e25b5b, #b93434); }}
.badge-off {{ background: #eef1f5; color: #7b8794; font-size: .8rem; }}
.badge-next {{ background: white; color: {NAVY}; border: 2px solid {NAVY}; font-size: .9rem; }}

/* schedule: the big next-game card */
.next-card {{ background: radial-gradient(circle at 15% 20%, #1d3a63 0%, {NAVY} 55%); border-bottom: 5px solid {GOLD};
  border-radius: 18px; padding: 18px 24px 20px; color: white; margin: 4px 0 14px;
  box-shadow: 0 10px 30px rgba(12,35,64,.25); }}
.next-label {{ color: {GOLD}; font-weight: 800; letter-spacing: 3px; font-size: .8rem; }}
.next-teams {{ display: flex; align-items: center; justify-content: space-between; gap: 18px; margin-top: 8px; }}
.next-teams .team-logo, .next-teams .team-initials {{ background: white; border-radius: 50%; padding: 8px;
  box-shadow: 0 0 0 4px rgba(179,155,90,.35); }}
.next-vs {{ flex: 1; text-align: center; }}
.next-count {{ font-size: 2.2rem; font-weight: 900; color: {GOLD}; letter-spacing: 1px; line-height: 1.1; }}
.next-opp {{ font-size: 1.35rem; font-weight: 800; }}
.next-info {{ color: #d9d2bd; font-size: .9rem; margin-top: 2px; }}
.odds {{ display: flex; height: 26px; border-radius: 999px; overflow: hidden; margin-top: 14px; font-size: .75rem;
  font-weight: 700; }}
.odds div {{ display: flex; align-items: center; justify-content: center; white-space: nowrap; overflow: hidden; }}
</style>""", unsafe_allow_html=True)

# ---------- motion ----------
# Small animations so the page feels alive: things slide, fill and count up when they appear.
# CSS animations are "keyframes": the look at the start (from) and at the end (to), and the browser
# fills in the frames in between. Each animation exists twice (an "a" and a "b" copy): when you pick
# another opponent the app swaps a for b, and because the name changed the browser plays it again.
# (Otherwise Streamlit just changes the numbers in place and nothing moves.)
motion_css = ""
for v in ["a", "b"]:
    motion_css += f"""
@keyframes grow-{v} {{ from {{ width: 0; }} }}
@keyframes count-{v} {{ from {{ --num: 0; }} to {{ --num: var(--to); }} }}
@keyframes in-left-{v} {{ from {{ opacity: 0; transform: translateX(-60px) rotate(-12deg) scale(.7); }} }}
@keyframes in-right-{v} {{ from {{ opacity: 0; transform: translateX(60px) rotate(12deg) scale(.7); }} }}
@keyframes pop-{v} {{ 0% {{ opacity: 0; transform: scale(.6); }} 70% {{ transform: scale(1.08); }} 100% {{ opacity: 1; transform: scale(1); }} }}
@keyframes up-{v} {{ from {{ opacity: 0; transform: translateY(14px); }} }}
.anim-{v} .mu-left .team-logo, .anim-{v} .mu-left .team-initials {{ animation: in-left-{v} .7s cubic-bezier(.2,.9,.3,1.2) both; }}
.anim-{v} .mu-right .team-logo, .anim-{v} .mu-right .team-initials {{ animation: in-right-{v} .7s cubic-bezier(.2,.9,.3,1.2) both; }}
.anim-{v} .count {{ animation: count-{v} 1.1s cubic-bezier(.2,.8,.2,1) forwards; }}
.anim-{v} .seg {{ animation: grow-{v} 1s cubic-bezier(.2,.8,.2,1) both; }}
.anim-{v} .seg:nth-child(2) {{ animation-delay: .15s; }}
.anim-{v} .seg:nth-child(3) {{ animation-delay: .3s; }}
.anim-{v} .chip {{ animation: pop-{v} .5s ease both; }}
.anim-{v} .mu-sub, .anim-{v} .mu-label {{ animation: up-{v} .6s ease both; }}
"""
st.markdown(f"""<style>
/* a number that can be animated (needed for the count-up) */
@property --num {{ syntax: '<integer>'; initial-value: 0; inherits: false; }}
.count {{ counter-reset: num var(--num); --num: var(--to); }}
.count::after {{ content: counter(num); }}
{motion_css}
@keyframes fade-up {{ from {{ opacity: 0; transform: translateY(16px); }} }}
@keyframes slide-in {{ from {{ opacity: 0; transform: translateX(-24px); }} }}
@keyframes grow {{ from {{ width: 0; }} }}
@keyframes shimmer {{ 0% {{ background-position: -400px 0; }} 100% {{ background-position: 400px 0; }} }}
@keyframes pulse {{ 0%, 100% {{ box-shadow: 0 0 0 4px rgba(179,155,90,.35); }} 50% {{ box-shadow: 0 0 0 10px rgba(179,155,90,.12); }} }}
/* every tab fades up when you open it */
.stTabs [data-baseweb="tab-panel"], .stTabs [role="tabpanel"] {{ animation: fade-up .45s ease both; }}
/* schedule: tiles pop, game cards slide in one after another, the odds bar fills, logos pulse */
.stat-tile {{ animation: fade-up .5s ease both; }}
.stat-tile:nth-child(2) {{ animation-delay: .06s; }} .stat-tile:nth-child(3) {{ animation-delay: .12s; }}
.stat-tile:nth-child(4) {{ animation-delay: .18s; }}
.game-card {{ animation: slide-in .45s ease both; }}
.odds div {{ animation: grow 1.1s cubic-bezier(.2,.8,.2,1) both; }}
.next-teams .team-logo, .next-teams .team-initials {{ animation: pulse 2.6s ease-in-out infinite; }}
/* the opponent picker: the picked team's card glows gold */
.st-key-opp_cards [data-testid="stVerticalBlock"]:has(> .stElementContainer [data-testid="stBaseButton-primary"]) {{
  border-color: {GOLD} !important; box-shadow: 0 0 0 3px rgba(179,155,90,.35), 0 10px 24px rgba(12,35,64,.15);
  transform: translateY(-3px); }}
.st-key-opp_cards [data-testid="stVerticalBlock"]:has(> .stElementContainer .stButton) {{ transition: all .25s ease; }}
.st-key-opp_cards [data-testid="stVerticalBlock"]:has(> .stElementContainer .stButton):hover {{ transform: translateY(-3px); }}
.st-key-opp_cards img {{ transition: transform .3s ease; }}
.st-key-opp_cards [data-testid="stVerticalBlock"]:has(> .stElementContainer .stButton):hover img {{ transform: scale(1.15) rotate(-4deg); }}

/* scout: the match-up card */
.matchup {{ background: radial-gradient(circle at 50% 0%, #1d3a63 0%, {NAVY} 60%); border-radius: 18px;
  border-bottom: 5px solid {GOLD}; padding: 18px 22px 20px; color: white; box-shadow: 0 10px 30px rgba(12,35,64,.25);
  margin-bottom: 10px; overflow: hidden; }}
.mu-top {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; }}
.mu-team {{ width: 150px; text-align: center; }}
.mu-team .team-logo, .mu-team .team-initials {{ background: white; border-radius: 50%; padding: 10px;
  box-shadow: 0 0 0 4px rgba(179,155,90,.35); margin: 0 auto; }}
.mu-name {{ font-weight: 800; margin-top: 8px; }}
.mu-sub {{ color: #d9d2bd; font-size: .82rem; }}
.mu-center {{ flex: 1; text-align: center; }}
.mu-label {{ color: {GOLD}; font-weight: 800; letter-spacing: 3px; font-size: .78rem; }}
.mu-big {{ font-size: 4.2rem; font-weight: 900; line-height: 1; margin: 4px 0; }}
.mu-big small {{ font-size: 2rem; color: {GOLD}; }}
.mu-score {{ font-size: 1.05rem; font-weight: 700; }}
.prob {{ display: flex; height: 34px; border-radius: 999px; overflow: hidden; margin-top: 16px; background: rgba(255,255,255,.08); }}
.seg {{ display: flex; align-items: center; justify-content: center; font-size: .8rem; font-weight: 800;
  white-space: nowrap; overflow: hidden; position: relative; }}
.seg-win {{ background: linear-gradient(90deg, #23874c, #34b36a); }}
.seg-tie {{ background: linear-gradient(90deg, #848d97, #a7afb8); }}
.seg-loss {{ background: linear-gradient(90deg, #b93434, #e25b5b); }}
.seg:after {{ content: ""; position: absolute; inset: 0; background: linear-gradient(90deg, transparent, rgba(255,255,255,.25), transparent);
  background-size: 400px 100%; animation: shimmer 2.8s linear infinite; }}
.chips {{ display: flex; gap: 8px; justify-content: center; flex-wrap: wrap; margin-top: 14px; }}
.chip {{ background: rgba(255,255,255,.1); border: 1px solid rgba(179,155,90,.6); border-radius: 999px;
  padding: 4px 12px; font-weight: 700; font-size: .85rem; }}
.chip b {{ color: {GOLD}; margin-left: 4px; }}
@media (max-width: 700px) {{ .mu-team {{ width: 90px; }} .mu-big {{ font-size: 3rem; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; transition: none !important; }} }}
</style>""", unsafe_allow_html=True)

# ---------- polish: tabs, headings, tables, boxes, sidebar ----------
st.markdown(f"""<style>
/* the tabs become a navy bar of pills; the open tab is gold */
.stTabs [data-baseweb="tab-list"], .stTabs [role="tablist"] {{ background: {NAVY}; border-radius: 14px; padding: 6px; gap: 4px;
  box-shadow: 0 6px 18px rgba(12,35,64,.18); position: sticky; top: 0; z-index: 99; overflow-x: auto; }}
.stTabs [data-baseweb="tab"], .stTabs [role="tab"] {{ color: #d9d2bd !important; border-radius: 10px !important; padding: 10px 18px !important;
  height: auto; transition: all .2s ease; background: transparent; }}
.stTabs [role="tab"] p {{ font-weight: 700; font-size: .95rem; }}
.stTabs [role="tab"]:hover {{ background: rgba(255,255,255,.08) !important; color: white !important; }}
.stTabs [role="tab"][aria-selected="true"] {{ background: linear-gradient(135deg, #c9b06e, {GOLD}) !important; color: {NAVY} !important;
  box-shadow: 0 4px 12px rgba(179,155,90,.45); }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"], .stTabs [role="tablist"] > :not([role="tab"]) {{ display: none; }}
.stTabs [role="tab"][aria-selected="true"] p {{ color: {NAVY}; }}
.stTabs [role="tab"]:not([aria-selected="true"]) p {{ color: #d9d2bd; }}
.stTabs [data-baseweb="tab-panel"], .stTabs [role="tabpanel"] {{ padding-top: 18px; }}
/* section titles get a gold bar on the left */
[data-testid="stHeadingWithActionElements"] h3 {{ border-left: 6px solid {GOLD}; padding-left: 12px; margin-top: 14px; }}
/* tables: rounded with a soft shadow */
[data-testid="stDataFrame"] {{ border-radius: 12px; overflow: hidden; box-shadow: 0 2px 10px rgba(12,35,64,.07);
  border: 1px solid #ece6d6; }}
/* blue "info" boxes become cream takeaway cards */
[data-testid="stAlertContainer"] {{ border-radius: 12px; border-left: 6px solid {GOLD}; background: #faf7ef !important;
  color: {NAVY} !important; }}
[data-testid="stAlertContainer"] p {{ color: {NAVY} !important; }}
/* fold-out sections */
[data-testid="stExpander"] details {{ border-radius: 12px; border: 1px solid #ece6d6; background: white; }}
[data-testid="stExpander"] summary:hover {{ color: {GOLD}; }}
/* dropdowns and the season buttons */
[data-baseweb="select"] > div {{ border-radius: 10px; }}
[data-testid="stButtonGroup"] button {{ border-radius: 999px !important; font-weight: 700; padding: 4px 16px; }}
[data-testid="stButtonGroup"] button[kind*="Active"] {{ background: {NAVY} !important; color: white !important; }}
/* charts sit on white cards */
[data-testid="stVegaLiteChart"], [data-testid="stArrowVegaLiteChart"] {{ background: white; border: 1px solid #ece6d6;
  border-radius: 14px; padding: 10px 6px 4px; box-sizing: border-box; overflow: hidden; box-shadow: 0 2px 10px rgba(12,35,64,.05); }}
/* sidebar: a navy title block */
[data-testid="stSidebar"] h1 {{ background: {NAVY}; color: white; border-radius: 12px; padding: 10px 14px;
  font-size: 1.15rem; border-bottom: 4px solid {GOLD}; }}

/* scout: strengths and weaknesses */
.sw {{ background: white; border: 1px solid #ece6d6; border-radius: 12px; padding: 10px 14px; margin-bottom: 8px;
  display: flex; gap: 12px; align-items: center; animation: fade-up .5s ease both; transition: all .2s; }}
.sw:hover {{ transform: translateX(4px); box-shadow: 0 6px 16px rgba(12,35,64,.10); }}
.sw-rank {{ min-width: 54px; height: 54px; border-radius: 12px; display: flex; flex-direction: column;
  align-items: center; justify-content: center; color: white; font-weight: 900; font-size: 1.3rem; line-height: 1; }}
.sw-rank small {{ font-size: .6rem; font-weight: 700; opacity: .85; }}
.sw-good .sw-rank {{ background: linear-gradient(135deg, #34b36a, #23874c); }}
.sw-bad .sw-rank {{ background: linear-gradient(135deg, #e25b5b, #b93434); }}
.sw-body {{ flex: 1; }}
.sw-title {{ font-weight: 800; color: {NAVY}; }}
.sw-line {{ font-size: .8rem; color: #7b8794; }}
.sw-bar {{ height: 8px; background: #eef1f5; border-radius: 999px; margin-top: 6px; position: relative; }}
.sw-bar div {{ height: 100%; border-radius: 999px; animation: grow 1s ease both; }}
.sw-good .sw-bar div {{ background: #2e9e5b; }} .sw-bad .sw-bar div {{ background: #d64545; }}
.sw-bar span {{ position: absolute; top: -3px; width: 3px; height: 14px; background: {NAVY}; border-radius: 2px; }}
.sw-col-title {{ font-weight: 800; font-size: 1.1rem; color: {NAVY}; margin-bottom: 8px; }}
.sw-none {{ color: #7b8794; font-style: italic; }}

/* scout: who to watch */
.players {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }}
.pcard {{ background: white; border: 1px solid #ece6d6; border-radius: 14px; padding: 12px 14px; position: relative;
  overflow: hidden; animation: fade-up .5s ease both; transition: all .2s; }}
.pcard:hover {{ transform: translateY(-4px); box-shadow: 0 10px 22px rgba(12,35,64,.12); border-color: {GOLD}; }}
.pcard .pnum {{ position: absolute; right: 10px; top: 2px; font-size: 2.6rem; font-weight: 900; color: #f1ebdc; }}
.pcard .pname {{ font-weight: 800; color: {NAVY}; position: relative; }}
.pcard .pclass {{ font-size: .78rem; color: #7b8794; position: relative; }}
.pcard .pstats {{ display: flex; gap: 14px; margin-top: 8px; position: relative; }}
.pcard .pstats div {{ text-align: center; }}
.pcard .pstats b {{ display: block; font-size: 1.3rem; color: {NAVY}; line-height: 1.1; }}
.pcard .pstats small {{ font-size: .65rem; color: #8a7a4c; font-weight: 700; letter-spacing: 1px; }}
.pcard .pstatus {{ margin-top: 8px; }}
.pcard.top {{ background: linear-gradient(135deg, white 60%, #f8f2e2); border-color: {GOLD}; }}

/* scout: game plan */
.plan {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
.plan-card {{ background: white; border: 1px solid #ece6d6; border-radius: 14px; overflow: hidden;
  animation: fade-up .5s ease both; transition: box-shadow .2s; }}
.plan-card:hover {{ box-shadow: 0 8px 20px rgba(12,35,64,.10); }}
.plan-head {{ background: {NAVY}; color: white; padding: 10px 14px; font-weight: 800; display: flex; gap: 8px;
  align-items: center; border-bottom: 3px solid {GOLD}; }}
.plan-card ul {{ margin: 0; padding: 10px 14px 10px 30px; }}
.plan-card li {{ margin: 4px 0; color: {NAVY}; font-size: .93rem; }}
.plan-card li::marker {{ color: {GOLD}; }}
@media (max-width: 700px) {{ .plan {{ grid-template-columns: 1fr; }} }}
.h2h-sum {{ display: flex; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }}
.h2h-sum div {{ background: white; border: 1px solid #ece6d6; border-radius: 12px; padding: 8px 16px; text-align: center; }}
.h2h-sum b {{ display: block; font-size: 1.5rem; color: {NAVY}; }}
.h2h-sum small {{ font-size: .7rem; font-weight: 700; color: #8a7a4c; letter-spacing: 1px; }}
.app-foot {{ text-align: center; color: #8a7a4c; font-size: .8rem; margin-top: 40px; padding: 16px;
  border-top: 1px solid #ece6d6; }}
</style>""", unsafe_allow_html=True)


# one look for every chart: the app's font, soft grid lines, no box around the chart, rounded bars
def banyans_chart_theme():
    return {"config": {
        "font": "Source Sans, Source Sans Pro, sans-serif",
        "view": {"stroke": None},
        "axis": {"labelColor": "#52606d", "titleColor": NAVY, "titleFontWeight": 700, "titleFontSize": 12,
                 "gridColor": "#eef1f5", "domain": False, "tickColor": "#e3e7ec", "labelFontSize": 12},
        "legend": {"labelColor": "#52606d", "titleColor": NAVY, "symbolType": "circle"},
        "bar": {"cornerRadiusEnd": 5},
        "line": {"strokeWidth": 3},
    }}


try:  # newer Altair
    alt.theme.register("banyans", enable=True)(banyans_chart_theme)
except AttributeError:  # older Altair
    alt.themes.register("banyans", banyans_chart_theme)
    alt.themes.enable("banyans")

tab_scout, tab_schedule, tab_conf, tab_wins, tab_players = st.tabs(
    ["🔍 Scout an opponent", "📅 Schedule", "🏆 Conference rankings", "💡 What wins games", "⚽ Players"])

# ---------- pieces used by more than one tab (game cards, logos, the schedule look) ----------
RESULT_WORDS = {"W": "Win", "T": "Tie", "L": "Loss"}
STRIP_COLORS = alt.Scale(domain=["Win", "Tie", "Loss", "Not played yet"],
                         range=["#2e9e5b", "#9aa3ad", "#d64545", "#e8e3d3"])


def stat_tiles(sched):
    # the four numbers at the top: record, conference record, conference points, goals
    played = sched[sched["result"].isin(["W", "T", "L"])]
    conf = played[played["conference_game"]]

    def record(df):
        # written win-loss-tie, the way the athletics website shows it
        return "-".join(str((df["result"] == r).sum()) for r in ["W", "L", "T"])

    points = int(conf["result"].map({"W": 3, "T": 1, "L": 0}).sum())
    tiles = [("Record", record(played), "wins - losses - ties"),
             ("Sun Conference", record(conf), "wins - losses - ties"),
             ("Conference points", str(points), "3 a win, 1 a tie"),
             ("Goals", f"{int(played['goals_for'].sum())}–{int(played['goals_against'].sum())}", "scored – allowed")]
    html = "".join(f'<div class="stat-tile"><div class="stat-label">{a}</div><div class="stat-value">{b}</div>'
                   f'<div class="stat-sub">{c}</div></div>' for a, b, c in tiles)
    st.markdown(f'<div class="stat-row">{html}</div>', unsafe_allow_html=True)


def results_strip(sched):
    # one colored square per game, in order: hover a square to see the game
    strip = sched.reset_index(drop=True).copy()
    strip["n"] = strip.index + 1
    strip["row"] = ""  # every square on the same line
    strip["Result"] = strip["result"].map(RESULT_WORDS).fillna("Not played yet")
    strip["letter"] = strip["result"].fillna("")
    strip["Date"] = strip["date"].dt.strftime("%b %d").fillna("TBA")
    strip["Score"] = strip.apply(lambda r: f"{int(r['goals_for'])}-{int(r['goals_against'])}"
                                 if pd.notna(r["result"]) else "", axis=1)
    base = alt.Chart(strip).encode(
        x=alt.X("n:O", title=None, axis=None),
        y=alt.Y("row:N", title=None, axis=None),
        tooltip=["Date", alt.Tooltip("opponent:N", title="Opponent"), "Result", "Score"])
    squares = base.mark_rect(cornerRadius=6, stroke="white", strokeWidth=4).encode(
        color=alt.Color("Result:N", scale=STRIP_COLORS, legend=None))  # the W/T/L letters say it already
    letters = base.mark_text(color="white", fontWeight="bold", fontSize=14).encode(text="letter:N")
    st.altair_chart((squares + letters).properties(height=56), width="stretch")


def points_race(sched):
    # conference points added up game by game: hover the line to see each game
    conf = sched[sched["conference_game"] & sched["result"].isin(["W", "T", "L"])].copy()
    if len(conf) < 2:
        return
    conf["Points"] = conf["result"].map({"W": 3, "T": 1, "L": 0}).cumsum()
    conf["Game"] = range(1, len(conf) + 1)
    conf["Result"] = conf["result"].map(RESULT_WORDS)
    conf["Score"] = conf["goals_for"].astype(int).astype(str) + "-" + conf["goals_against"].astype(int).astype(str)
    conf["Max"] = conf["Game"] * 3  # what a perfect record would have
    tips = [alt.Tooltip("Game:Q", title="Conference game"), alt.Tooltip("opponent:N", title="Opponent"),
            "Result", "Score", alt.Tooltip("Points:Q", title="Points so far")]
    best = alt.Chart(conf).mark_line(strokeDash=[4, 4], color="#c9ced6").encode(x="Game:Q", y="Max:Q")
    area = alt.Chart(conf).mark_area(color=GOLD, opacity=0.18, interpolate="monotone").encode(x="Game:Q", y="Points:Q")
    line = alt.Chart(conf).mark_line(color=NAVY, strokeWidth=3, interpolate="monotone").encode(
        x=alt.X("Game:Q", title="Conference game", axis=alt.Axis(tickMinStep=1)),
        y=alt.Y("Points:Q", title="Points"))
    dots = alt.Chart(conf).mark_circle(size=140, stroke="white", strokeWidth=2).encode(
        x="Game:Q", y="Points:Q", color=alt.Color("Result:N", scale=RESULT_COLORS, legend=None), tooltip=tips)
    st.markdown("##### Conference points, game by game")
    st.altair_chart((best + area + line + dots).properties(height=230), width="stretch")
    st.caption("Dashed line = winning every conference game. Hover a dot to see the game.")


def game_card(r, chances=None, extra=""):
    # one game as a card: date block, logo, opponent, tags and the result badge
    d = r["date"]
    date_block = (f'<div class="date-block"><div class="dm">{d.strftime("%b").upper()}</div>'
                  f'<div class="dd">{d.day}</div><div class="dw">{d.strftime("%a")}</div></div>'
                  if pd.notna(d) else '<div class="date-block"><div class="dd">TBA</div></div>')
    where = {"home": "vs", "away": "at", "neutral": "vs"}.get(r["home_away"], "vs")
    tags = [f'<span class="tag tag-{r["home_away"]}">{r["home_away"].title()}</span>']
    if r["conference_game"]:
        tags.append('<span class="tag tag-conf">★ Sun Conference</span>')
    if isinstance(r.get("note"), str) and r["note"]:
        tags.append(f'<span class="tag">{r["note"]}</span>')
    if chances:
        tags.append(f'<span class="tag tag-chance">Model: {chances["Win"]:.0f}% win</span>')
    place = r.get("location") if isinstance(r.get("location"), str) else ""
    sub = " · ".join(x for x in [place, extra] if x)
    if r["result"] in RESULT_WORDS:
        badge = (f'<div class="badge badge-{r["result"]}"><span>{r["result"]}</span>'
                 f'{int(r["goals_for"])}-{int(r["goals_against"])}</div>')
    elif r["status"] in ["Postponed", "Canceled"]:
        badge = f'<div class="badge badge-off">{r["status"]}</div>'
    else:
        badge = f'<div class="badge badge-next">{r["time"] or "TBA"}</div>'
    return (f'<div class="game-card">{date_block}{logo_html(r.get("opp_key"), r.get("logo"), r["opponent"])}'
            f'<div class="game-main"><div class="game-opp"><span class="where">{where}</span> {r["opponent"]}</div>'
            f'<div class="game-tags">{"".join(tags)}</div>'
            + (f'<div class="game-sub">{sub}</div>' if sub else "") +
            f'</div>{badge}</div>')


def game_list(sched, extras=None):
    # all the cards, with a heading for each month
    html, month = [], None
    for i, r in sched.reset_index(drop=True).iterrows():
        m = r["date"].strftime("%B") if pd.notna(r["date"]) else "Date to be announced"
        if m != month:
            html.append(f'<div class="month">{m}</div>')
            month = m
        card = game_card(r, chances_for(r), extras[i] if extras else "")
        # each card slides in a moment after the one above it
        card = card.replace('<div class="game-card">', f'<div class="game-card" style="animation-delay:{min(i, 20) * 0.04:.2f}s">', 1)
        html.append(card)
    st.markdown("".join(html), unsafe_allow_html=True)


def next_game_card(nxt, chances):
    # the big navy card for the next game, like a match-day poster
    today = pd.Timestamp.today().normalize()
    days = (nxt["date"] - today).days
    count = "TODAY" if days == 0 else "TOMORROW" if days == 1 else f"{days} DAYS"
    venue = {"home": "Home", "away": "Away", "neutral": "Neutral site"}[nxt["home_away"]]
    info = " · ".join(x for x in [nxt["date"].strftime("%A, %B %d"), nxt["time"], venue,
                                  nxt["location"] if isinstance(nxt["location"], str) else ""] if x)
    bar = ""
    if chances:
        w, t, l = chances["Win"], chances["Tie"], chances["Loss"]
        bar = (f'<div class="odds"><div style="width:{w}%;background:#2e9e5b">{w:.0f}% win</div>'
               f'<div style="width:{t}%;background:#9aa3ad">{t:.0f}%</div>'
               f'<div style="width:{l}%;background:#d64545">{l:.0f}%</div></div>')
    home_logo = logo_html("ncf", "", "New College", size=72)
    away_logo = logo_html(nxt.get("opp_key"), nxt.get("logo"), nxt["opponent"], size=72)
    st.markdown(
        f'<div class="next-card"><div class="next-label">NEXT GAME</div>'
        f'<div class="next-teams">{home_logo}<div class="next-vs">'
        f'<div class="next-count">{count}</div><div class="next-opp">vs {nxt["opponent"]}</div>'
        f'<div class="next-info">{info}</div></div>{away_logo}</div>{bar}</div>',
        unsafe_allow_html=True)


def chances_for(r):
    # the model's chances for an upcoming conference game (from the Scout tab's ratings)
    if r.get("opp_key") not in prof.index or r["status"] != "Upcoming":
        return None
    venue = r["home_away"] if r["home_away"] in ["home", "away"] else "neutral"
    return sc.result_chances(*sc.expected_goals(g, prof, us, r["opp_key"], venue))


# =====================================================================
# 1. SCOUT AN OPPONENT
# =====================================================================
with tab_scout:
    others = [t for t in prof.index if t != us]
    head_col, venue_col = st.columns([3, 2])
    head_col.markdown("#### Pick an opponent")
    venue_label = venue_col.radio("Where is the game?", ["Home", "Away", "Neutral"], horizontal=True, key="venue")
    venue = venue_label.lower()

    # --- pick an opponent: one card per team, click "Scout" to open its report ---
    if st.session_state.get("opp") not in others:
        st.session_state["opp"] = others[0]
    # one small card per team in one row; on narrow screens the cards wrap onto a
    # second row instead of getting squeezed (the CSS targets only this container)
    st.markdown("""<style>
    @media (max-width: 1300px) and (min-width: 641px) {
      .st-key-opp_cards [data-testid="stHorizontalBlock"] {flex-wrap: wrap;}
      .st-key-opp_cards [data-testid="stColumn"] {flex: 0 0 calc(25% - 0.75rem); min-width: 0;}
    }
    </style>""", unsafe_allow_html=True)
    cols = st.container(key="opp_cards").columns(len(others))
    for i, team in enumerate(others):
        h2h_cards = sc.head_to_head(games, us, team)
        record = "-".join(str((h2h_cards["result"] == r).sum()) for r in ["W", "T", "L"])
        win = sc.result_chances(*sc.expected_goals(g, prof, us, team, venue))["Win"]
        with cols[i].container(border=True):
            logo = f"assets/logos/{team}.png"
            if os.path.exists(logo):
                st.image(logo, width=44)
            st.caption(f"**{win:.0f}%** to win  \n{record} W-T-L")
            picked_now = st.session_state["opp"] == team
            # the button itself carries the team name, so the card stays short
            if st.button(SHORT_NAMES[team], key=f"scout_{team}", width="stretch", help=eda.TEAM_NAMES[team],
                         type="primary" if picked_now else "secondary"):
                st.session_state["opp"] = team
                st.rerun()
    opp = st.session_state["opp"]
    opp_name = eda.TEAM_NAMES[opp]

    # --- prediction ---
    our_xg, their_xg = sc.expected_goals(g, prof, us, opp, venue)
    chances = sc.result_chances(our_xg, their_xg)
    st.subheader(f"{our_name} vs {opp_name}: what to expect")

    # every time the opponent or the venue changes, switch the animations from the "a" copy to the
    # "b" copy (or back), so they play again (see the motion part at the top)
    if st.session_state.get("mu_sig") != (opp, venue):
        st.session_state["mu_sig"] = (opp, venue)
        st.session_state["mu_flip"] = not st.session_state.get("mu_flip", False)
    v = "a" if st.session_state["mu_flip"] else "b"
    w, t, l = round(chances["Win"]), round(chances["Tie"]), round(chances["Loss"])
    venue_word = {"home": "AT HOME", "away": "AWAY", "neutral": "NEUTRAL SITE"}[venue]
    chips = "".join(f'<span class="chip" style="animation-delay:{0.5 + 0.12 * i:.2f}s">{a}-{b}<b>{p:.0f}%</b></span>'
                    for i, (a, b, p) in enumerate(sc.likely_scores(our_xg, their_xg)))
    # the match-up card: logos fly in, the chance to win counts up, the bar fills from the left
    st.markdown(
        f'<div class="matchup anim-{v}"><div class="mu-top">'
        f'<div class="mu-team mu-left">{logo_html(us, "", our_name, size=84)}<div class="mu-name">{our_name}</div>'
        f'<div class="mu-sub">expects {our_xg:.1f} goals</div></div>'
        f'<div class="mu-center"><div class="mu-label">CHANCE TO WIN · {venue_word}</div>'
        f'<div class="mu-big"><span class="count" style="--to:{w}"></span><small>%</small></div>'
        f'<div class="mu-score">Expected score {our_xg:.1f} – {their_xg:.1f}</div></div>'
        f'<div class="mu-team mu-right">{logo_html(opp, "", opp_name, size=84)}<div class="mu-name">{opp_name}</div>'
        f'<div class="mu-sub">expects {their_xg:.1f} goals</div></div></div>'
        f'<div class="prob"><div class="seg seg-win" style="width:{chances["Win"]}%">Win {w}%</div>'
        f'<div class="seg seg-tie" style="width:{chances["Tie"]}%">Tie {t}%</div>'
        f'<div class="seg seg-loss" style="width:{chances["Loss"]}%">Loss {l}%</div></div>'
        f'<div class="chips"><span class="mu-sub" style="align-self:center">Most likely scores:</span>{chips}</div>'
        f'</div>', unsafe_allow_html=True)

    # --- head to head ---
    h2h = sc.head_to_head(games, us, opp)
    st.subheader("Past meetings")
    if h2h.empty:
        st.info(f"{our_name} hasn't played {opp_name} in our data.")
    else:
        w, t, l = [(h2h["result"] == r).sum() for r in ["W", "T", "L"]]
        boxes = [("WINS", w), ("TIES", t), ("LOSSES", l),
                 ("GOALS", f"{h2h['goals_for'].sum()}–{h2h['goals_against'].sum()}")]
        st.markdown('<div class="h2h-sum">' + "".join(f"<div><b>{b}</b><small>{a}</small></div>" for a, b in boxes)
                    + "</div>", unsafe_allow_html=True)
        # the same game cards as the Schedule tab
        cards = h2h.assign(opponent=opp_name, opp_key=opp, conference_game=True, status="Final", time="",
                           note="", logo="", location="").sort_values("date")
        game_list(cards, [f"{r.season} season · shots {r.shots_for}–{r.shots_against}" for r in cards.itertuples()])

    # --- side by side ---
    st.subheader("How the two teams compare")
    st.caption(f"Rank among the {len(prof)} conference teams (1 = best). Hover a dot for the real number.")
    ranks = sc.conference_ranks(prof)
    rows = []
    for stat, label in sc.LABELS.items():
        for team, color_name in [(us, our_name), (opp, opp_name)]:
            rows.append({"Stat": label, "Team": color_name, "Rank": int(ranks.loc[team, stat]),
                         "Value": float(prof.loc[team, stat])})
    comp = pd.DataFrame(rows)
    st.altair_chart(
        alt.Chart(comp).mark_circle(size=220, opacity=0.9).encode(
            x=alt.X("Rank:Q", scale=alt.Scale(domain=[len(prof) + 0.5, 0.5]),
                    axis=alt.Axis(values=list(range(1, len(prof) + 1)), title="← worse        rank in conference        better →")),
            y=alt.Y("Stat:N", sort=list(sc.LABELS.values()), title=None, axis=alt.Axis(labelLimit=320)),
            color=alt.Color("Team:N", scale=alt.Scale(domain=[our_name, opp_name], range=[US_COLOR, THEM_COLOR]),
                            legend=alt.Legend(orient="top", title=None)),
            tooltip=["Team", "Stat", alt.Tooltip("Value:Q", format=".2f"), "Rank"],
        ).properties(height=420),
        width="stretch")

    # --- strengths and weaknesses ---
    strong, weak, total = sc.strengths_weaknesses(prof, opp)
    def sw_cards(items, good):
        # one card per stat: the rank as a big badge, and a bar showing their number against the
        # conference average (the dark tick on the bar)
        if not items:
            return '<div class="sw-none">' + ("Nothing stands out: they are not top 3 in any stat." if good
                                              else "No clear weakness: they are not bottom 3 in any stat.") + "</div>"
        html = ""
        for i, (label, rank, value) in enumerate(items):
            col = {v: k for k, v in sc.LABELS.items()}[label]
            avg, top = prof[col].mean(), prof[col].max() or 1
            html += (f'<div class="sw sw-{"good" if good else "bad"}" style="animation-delay:{i * .08:.2f}s">'
                     f'<div class="sw-rank">#{rank}<small>OF {total}</small></div><div class="sw-body">'
                     f'<div class="sw-title">{label}</div>'
                     f'<div class="sw-line">{value:.1f} · {sc.rank_words(label, rank, total)} · conference average {avg:.1f}</div>'
                     f'<div class="sw-bar"><div style="width:{value / top * 100:.0f}%"></div>'
                     f'<span style="left:{avg / top * 100:.0f}%"></span></div></div></div>')
        return html

    s1, s2 = st.columns(2)
    s1.markdown(f'<div class="sw-col-title">💪 What {opp_name} is good at</div>' + sw_cards(strong, True),
                unsafe_allow_html=True)
    s2.markdown(f'<div class="sw-col-title">🎯 Where {opp_name} is weak</div>' + sw_cards(weak, False),
                unsafe_allow_html=True)

    # --- when goals happen ---
    st.subheader(f"⏱️ When {opp_name} scores and concedes")
    timing = sc.goal_timing(goals, opp, picked, conf_only)
    if timing.sum().sum() == 0:
        st.info("No box scores for these settings.")
    else:
        t = timing.reset_index().melt(id_vars="window", var_name="Type", value_name="Goals")
        t["Share"] = t["Goals"] / t.groupby("Type")["Goals"].transform("sum").replace(0, 1) * 100
        st.altair_chart(
            alt.Chart(t).mark_bar().encode(
                x=alt.X("window:N", sort=sc.WINDOW_NAMES, title="Minute of the game", axis=alt.Axis(labelAngle=0)),
                xOffset=alt.XOffset("Type:N", sort=["Goals scored", "Goals allowed"]),
                y=alt.Y("Share:Q", title="% of their goals"),
                color=alt.Color("Type:N", scale=alt.Scale(domain=["Goals scored", "Goals allowed"],
                                                          range=[THEM_COLOR, "#7b8794"]),
                                legend=alt.Legend(orient="top", title=None)),
                tooltip=[alt.Tooltip("window:N", title="Minutes"), "Type", "Goals",
                         alt.Tooltip("Share:Q", format=".0f", title="% of their goals")],
            ).properties(height=260),
            width="stretch")
        st.caption(f"From {timing['Goals scored'].sum()} goals scored and {timing['Goals allowed'].sum()} allowed "
                   "in the box scores of the seasons you picked.")

    # --- who to watch ---
    st.subheader(f"👀 Who to watch on {opp_name}")
    danger = sc.dangerous_players(goals, opp, picked, conf_only, n=8)
    if danger.empty:
        st.info("No goals in the box scores for these settings.")
    else:
        d = sc.add_roster(danger, rosters, opp)
        if "Next season" in d.columns:
            leaving = d[d["Next season"] == "❌ Leaving"]
            share = leaving["Goals + assists"].sum() / d["Goals + assists"].sum() * 100
            if len(leaving):
                st.caption(f"{len(leaving)} of these players are seniors or grad students and won't be back next "
                           f"season. They made {share:.0f}% of the goals and assists below.")
        else:
            st.caption("Run `python roster.py` to see each player's class year and who is back next season.")
        # one card per player, most dangerous first (the big number in the corner is his rank)
        status_tag = {"✅ Back": '<span class="tag tag-chance">Back next season</span>',
                      "❌ Leaving": '<span class="tag tag-away">Leaving after 2026</span>',
                      "Already gone": '<span class="tag">Already gone</span>'}
        cards = ""
        for i, (name, r) in enumerate(d.iterrows()):
            year = r.get("Class (2026)", "-")
            cards += (f'<div class="pcard{" top" if i < 3 else ""}" style="animation-delay:{i * .05:.2f}s">'
                      f'<div class="pnum">{i + 1}</div><div class="pname">{name}</div>'
                      f'<div class="pclass">{year if year != "-" else "Not on the 2026 roster"}</div>'
                      f'<div class="pstats"><div><b>{r["Goals"]}</b><small>GOALS</small></div>'
                      f'<div><b>{r["Assists"]}</b><small>ASSISTS</small></div></div>'
                      f'<div class="pstatus">{status_tag.get(r.get("Next season"), "")}</div></div>')
        st.markdown(f'<div class="players">{cards}</div>', unsafe_allow_html=True)

    # --- game plan ---
    st.subheader("📋 Game plan")
    st.caption("Only differences that are clear (about 10% or more from the conference average) make the list.")
    plan = sc.game_plan(prof, us, opp, timing, games=games, danger=danger)
    icons = {"When we have the ball": "⚽", "When they have the ball": "🛡️",
             "Set pieces and discipline": "🚩", "Game management": "⏱️"}
    cards = "".join(f'<div class="plan-card" style="animation-delay:{i * .08:.2f}s">'
                    f'<div class="plan-head">{icons.get(section, "📋")} {section}</div>'
                    f'<ul>{"".join(f"<li>{tip}</li>" for tip in tips)}</ul></div>'
                    for i, (section, tips) in enumerate(plan.items()) if tips)
    st.markdown(f'<div class="plan">{cards}</div>', unsafe_allow_html=True)

    # --- AI scouting report (the LLM part) ---
    st.subheader("📝 AI scouting report")
    st.caption("A small open-source language model (Qwen2.5, running on this computer) writes a report "
               "from the numbers above. It only gets those facts, so it can't look anything up.")
    report_key = f"report_{us}_{opp}_{venue}_{picked}_{conf_only}"
    # the online version has no AI libraries (the model is too big for the free server), so hide the button there
    has_llm = importlib.util.find_spec("transformers") is not None
    if not has_llm:
        st.info("The AI report only runs on the laptop version of this app. "
                "The model is about 3 GB, too big for the free web server.")
    elif st.button("✍️ Write the scouting report", type="primary"):
        import llm
        facts = llm.build_facts(our_name, opp_name, venue, chances, (our_xg, their_xg), h2h,
                                strong, weak, timing, danger, plan)
        with st.spinner("Writing the report (about 20-60 seconds, longer the first time)..."):
            generator = get_llm()
            st.session_state[report_key] = llm.scouting_report(generator, facts)
    if report_key in st.session_state:
        with st.container(border=True):
            st.markdown(st.session_state[report_key])
        st.caption("Written by an AI model from the stats above. Double-check it before sharing with the team.")

    with st.expander("How is the chance to win calculated?"):
        st.markdown(
            "1. For each team we compare goals scored and goals allowed per game with the conference average. "
            "That gives an **attack strength** and a **defense strength**.\n"
            "2. Expected goals = average goals × our attack strength × their defense weakness "
            "(and the other way around), adjusted for home field.\n"
            "3. A **Poisson distribution** turns expected goals into the chance of every score from 0-0 to 10-10, "
            "and we add up the wins, ties and losses.\n\n"
            "**Does it work?** For every 2025 and 2026 conference game, we ran the model using only the "
            "games played before that day (like a coach preparing for it) and checked what happened.")
        bt = get_backtest(games, half_life)
        b1, b2, b3 = st.columns(3)
        b1.metric("Model picked the right result", f"{bt['correct'].mean() * 100:.0f}%", help=f"{len(bt)} games")
        b2.metric("Guessing 'the better record wins'", f"{bt['record_pick_correct'].mean() * 100:.0f}%",
                  help="Pick the team with more points per game in the earlier conference games "
                       "(home team if they are level). This is the tougher rule to beat.")
        b3.metric("Guessing 'the home team wins'", f"{bt['home_pick_correct'].mean() * 100:.0f}%")
        # one season can look very different from the other, so show them separately too
        by_season = bt.groupby("season")[["correct", "record_pick_correct"]].mean() * 100
        st.caption("By season: " + " · ".join(
            f"{s}: model {row['correct']:.0f}% vs better record {row['record_pick_correct']:.0f}%"
            for s, row in by_season.iterrows())
            + ". Ties: " + " · ".join(f"{s}: {t:.0f}% of games" for s, t in
                                      (bt.groupby("season")["actual"].apply(lambda a: (a == "Tie").mean() * 100)).items())
            + ". The model almost never picks a tie, so a season with many ties is much harder to call.")
        # is 76% real or luck? each game is in the data twice (once from each team's side),
        # so count half the rows as real games and build a 95% range around the accuracy
        acc = bt["correct"].mean()
        real_games = len(bt) / 2
        margin = 1.96 * (acc * (1 - acc) / real_games) ** 0.5
        st.caption(f"That is about {real_games:.0f} real games (each one shows up once for each team). "
                   f"With that many games the true accuracy is likely between {(acc - margin) * 100:.0f}% "
                   f"and {(acc + margin) * 100:.0f}%, so the model clearly beats guessing 'home team wins' "
                   "and is ahead of 'better record wins'. "
                   "Team averages are less certain: with about 20 games per team, middle-of-the-table "
                   "teams are often too close to tell apart.")

# =====================================================================
# 2. SCHEDULE: this season's games and results, and every past season
# =====================================================================
# The game list and the next-game card are built from small pieces of HTML (the language web pages
# are written in) with our own styles, because Streamlit's tables can't show logos or colored badges.
# The styles (the CSS) are at the top of the app, in the <style> block.
with tab_schedule:
    season_now = sch.tracker_season()
    # past seasons come from the box scores we already scraped (games.csv)
    ours_all = games[games["team"] == us].copy()
    past = sorted([s for s in ours_all["season"].unique() if s != season_now], reverse=True)
    options = [f"{season_now} season"] + [str(s) for s in past]
    pick = st.segmented_control("Season", options, default=options[0], label_visibility="collapsed") or options[0]

    if pick == options[0]:
        # ---------------- this season: the live tracker ----------------
        sched, source = get_schedule(season_now)
        if source == "none":
            st.markdown(
                f'<div class="next-card"><div class="next-label">{season_now} SEASON</div>'
                f'<div class="next-teams">{logo_html("ncf", "", "New College", size=72)}<div class="next-vs">'
                f'<div class="next-count">COMING SOON</div><div class="next-opp">The {season_now} schedule '
                f'isn\'t posted yet</div><div class="next-info">This tab checks gomightybanyans.com every few '
                f'hours and fills in by itself once it is, with results added after each game.</div></div>'
                f'</div></div>', unsafe_allow_html=True)
            with st.expander("Want it here sooner? Type the schedule in yourself"):
                st.markdown(
                    f"1. Download the empty schedule below (or run `python schedule.py`, which makes the same file).\n"
                    f"2. Fill one row per game: **date** like 2027-08-28, **opponent**, and **home_away** "
                    f"(home, away or neutral). Time and place are optional.\n"
                    f"3. Save it as `{sch.manual_path(season_now)}` in the app folder and refresh the page.\n\n"
                    "After each game you can type our score in **goals_for** and theirs in **goals_against**. "
                    "Once the website has the schedule, the app uses the website instead.")
                template = pd.DataFrame(columns=["date", "time", "opponent", "home_away", "location",
                                                 "goals_for", "goals_against"])
                st.download_button("Download the empty schedule (CSV)", template.to_csv(index=False),
                                   file_name=f"ncf_{season_now}_manual.csv", mime="text/csv")
        else:
            sched = sched.sort_values("date").reset_index(drop=True)
            today = pd.Timestamp.today().normalize()
            upcoming = sched[(sched["status"] == "Upcoming") & (sched["date"] >= today)]
            if upcoming.empty:
                st.success(f"No games left on the {season_now} schedule. That's the season!")
            else:
                nxt = upcoming.iloc[0]
                chances = chances_for(nxt)
                next_game_card(nxt, chances)
                if chances:
                    def pick_next(team=nxt["opp_key"], venue=nxt["home_away"]):
                        # runs when the button is clicked, before the page redraws: picks this
                        # opponent and venue in the Scout tab so the report is ready there
                        st.session_state["opp"] = team
                        st.session_state["venue"] = venue.title()
                        st.session_state["scout_ready"] = True

                    st.button(f"🔍 Get the {SHORT_NAMES[nxt['opp_key']]} scouting report ready", type="primary",
                              on_click=pick_next)
                    if st.session_state.pop("scout_ready", False):
                        st.success("Done. Open the **🔍 Scout an opponent** tab at the top.")

            stat_tiles(sched)
            results_strip(sched)
            points_race(sched)
            game_list(sched)

            src_col, btn_col = st.columns([4, 1])
            src_col.caption({"website": "Live from gomightybanyans.com, checked again every 6 hours, so new "
                                        "results show up on their own.",
                             "saved": "From the last copy saved by `python schedule.py` (the website couldn't "
                                      "be reached).",
                             "manual": f"From the hand-typed file `{sch.manual_path(season_now)}`. The app switches "
                                       "to the website by itself once the schedule is posted there."}[source])
            if source == "website" and btn_col.button("🔄 Check again now"):
                get_schedule.clear()  # forget the saved copy so the next run downloads it again
                st.rerun()
    else:
        # ---------------- a past season, from our scraped data ----------------
        season = int(pick)
        past_games = ours_all[ours_all["season"] == season].sort_values("date").copy()
        past_games["status"], past_games["time"], past_games["note"], past_games["logo"] = "Final", "", "", ""
        past_games["location"] = ""
        if not past_games["conference_game"].any():
            st.caption("New College wasn't in the Sun Conference yet, so none of these count as conference games.")
        stat_tiles(past_games)
        results_strip(past_games)
        points_race(past_games)
        extras = [f"Shots {r.shots_for}–{r.shots_against} · on target {r.sog_for}–{r.sog_against}"
                  for r in past_games.itertuples()]
        game_list(past_games, extras)
        st.caption("Only games with a box score are listed (postponed or canceled games are left out).")

    # --- every season side by side ---
    with st.expander("Every season at a glance"):
        summary = []
        for season, sg in ours_all.groupby("season"):
            conf = sg[sg["conference_game"]]
            summary.append({
                "Season": str(season), "Games": len(sg),
                "Record (W-L-T)": "-".join(str((sg["result"] == r).sum()) for r in ["W", "L", "T"]),
                "Conference (W-L-T)": "-".join(str((conf["result"] == r).sum()) for r in ["W", "L", "T"])
                                      if len(conf) else "-",
                "Conference points": int(conf["points"].sum()) if len(conf) else None,
                "Goals scored": int(sg["goals_for"].sum()), "Goals allowed": int(sg["goals_against"].sum()),
            })
        st.dataframe(pd.DataFrame(summary).sort_values("Season", ascending=False), hide_index=True, width="stretch")

# =====================================================================
# 3. CONFERENCE RANKINGS
# =====================================================================
with tab_conf:
    st.subheader("Who is best at what?")
    stat_label = st.selectbox("Pick a stat", list(sc.LABELS.values()))
    stat = {v: k for k, v in sc.LABELS.items()}[stat_label]
    lower_better = stat in sc.LOWER_IS_BETTER
    rank_df = prof.reset_index()[["team", "team_name", stat, "games"]].rename(columns={stat: "value"})
    rank_df["highlight"] = rank_df["team"].map(lambda t: our_name if t == us else "Other teams")
    rank_df["logo"] = rank_df["team"].map(logo_src)
    # the same sort in every layer of the chart, or the layers disagree and fall back to A-Z
    order = list(rank_df.sort_values("value", ascending=lower_better)["team_name"])
    y = alt.Y("team_name:N", sort=order, title=None, axis=alt.Axis(labelLimit=250, labelFontWeight=600))
    tips = [alt.Tooltip("team_name:N", title="Team"), alt.Tooltip("value:Q", title=stat_label, format=".2f"),
            alt.Tooltip("games:Q", title="Games")]
    bars = alt.Chart(rank_df).mark_bar(height=24).encode(
        x=alt.X("value:Q", title=stat_label, scale=alt.Scale(domainMax=float(rank_df["value"].max()) * 1.18)), y=y,
        color=alt.Color("highlight:N", scale=alt.Scale(domain=[our_name, "Other teams"],
                                                       range=[US_COLOR, OTHER_COLOR]), legend=None),
        tooltip=tips)
    # the number at the end of each bar, then the team's logo
    labels = alt.Chart(rank_df).mark_text(align="left", dx=38, fontWeight="bold", color=NAVY).encode(
        x="value:Q", y=alt.Y("team_name:N", sort=order), text=alt.Text("value:Q", format=".1f"))
    logos = alt.Chart(rank_df).mark_image(width=26, height=26, align="left", dx=6).encode(
        x="value:Q", y=alt.Y("team_name:N", sort=order), url="logo:N", tooltip=tips)
    st.altair_chart((bars + labels + logos).properties(height=360), width="stretch")
    st.caption("Lower is better for this stat, so the best team is on top." if lower_better
               else "Best team on top.")

    st.subheader(f"{our_name} season by season")
    table = eda.team_season_table(games, conference_only=conf_only)
    ours = table[table["team_name"] == our_name]
    long = ours.melt(id_vars="season", value_vars=["goals_for_pg", "goals_against_pg"],
                     var_name="stat", value_name="per game")
    long["stat"] = long["stat"].map({"goals_for_pg": "Goals scored", "goals_against_pg": "Goals allowed"})
    st.altair_chart(
        alt.Chart(long).mark_line(point=alt.OverlayMarkDef(size=90)).encode(
            x=alt.X("season:O", title="Season", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("per game:Q", title="Goals per game"),
            color=alt.Color("stat:N", scale=alt.Scale(domain=["Goals scored", "Goals allowed"],
                                                      range=[US_COLOR, THEM_COLOR]),
                            legend=alt.Legend(orient="top", title=None)),
            tooltip=["season", "stat", alt.Tooltip("per game:Q", format=".2f")],
        ).properties(height=280),
        width="stretch")

    with st.expander("Full standings table"):
        nice = table.rename(columns={"team_name": "Team", "season": "Season", "games": "Games", "wins": "Wins",
                                     "ties": "Ties", "losses": "Losses", "points_per_game": "Points per game",
                                     "goals_for_pg": "Goals scored per game", "goals_against_pg": "Goals allowed per game",
                                     "shots_pg": "Shots per game", "sog_pg": "Shots on target per game"})
        st.dataframe(nice.sort_values(["Season", "Points per game"], ascending=[False, False]),
                     hide_index=True, width="stretch")

# =====================================================================
# 4. WHAT WINS GAMES
# =====================================================================
with tab_wins:
    st.subheader("Which stats go with winning?")
    st.caption("Correlation with goal difference, using every game in the settings. "
               "Longer bar = stronger link. Green = helps you win, red = goes with losing.")
    corr = eda.correlation_table(g)["goal_diff"].drop(["goal_diff", "points", "goals_for", "goals_against"])
    corr_df = corr.reset_index()
    corr_df.columns = ["stat", "corr"]
    corr_df["Stat"] = corr_df["stat"].map(GAME_LABELS)
    corr_df["Effect"] = corr_df["corr"].map(lambda c: "Goes with winning" if c > 0 else "Goes with losing")
    corr_df["Strength"] = corr_df["corr"].abs().map(
        lambda c: "strong" if c >= 0.5 else "moderate" if c >= 0.3 else "weak")
    st.altair_chart(
        alt.Chart(corr_df).mark_bar().encode(
            x=alt.X("corr:Q", title="Link with goal difference (-1 to 1)", scale=alt.Scale(domain=[-1, 1])),
            y=alt.Y("Stat:N", sort="-x", title=None, axis=alt.Axis(labelLimit=250)),
            color=alt.Color("Effect:N", scale=alt.Scale(domain=["Goes with winning", "Goes with losing"],
                                                        range=["#2e9e5b", "#d64545"]), legend=None),
            tooltip=["Stat", alt.Tooltip("corr:Q", format=".2f", title="Correlation"), "Strength"],
        ).properties(height=300),
        width="stretch")
    best = corr_df.sort_values("corr", ascending=False).iloc[0]
    worst = corr_df.sort_values("corr").iloc[0]
    st.info(f"**Takeaway:** {best['Stat']} has the strongest link with winning ({best['corr']:.2f}). "
            f"{worst['Stat']} goes most with losing ({worst['corr']:.2f}). "
            "Getting shots on target matters more than just shooting a lot.")

    st.subheader("Does home field matter?")
    ha = eda.home_away_table(g).reset_index()
    ha["Where"] = ha["home_away"].str.title()
    hc1, hc2 = st.columns([1, 1])
    hc1.altair_chart(
        alt.Chart(ha).mark_bar(size=60).encode(
            x=alt.X("Where:N", title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("win_pct:Q", title="Win %", scale=alt.Scale(domain=[0, 100])),
            color=alt.Color("Where:N", scale=alt.Scale(domain=["Home", "Away"], range=[US_COLOR, OTHER_COLOR]),
                            legend=None),
            tooltip=["Where", alt.Tooltip("win_pct:Q", format=".0f", title="Win %"), alt.Tooltip("games:Q", title="Games")],
        ).properties(height=260),
        width="stretch")
    if len(ha) == 2:
        home_row = ha.set_index("home_away").loc["home"]
        away_row = ha.set_index("home_away").loc["away"]
        hc2.metric("Home teams win", f"{home_row['win_pct']:.0f}%")
        hc2.metric("Away teams win", f"{away_row['win_pct']:.0f}%")
        hc2.caption(f"Home teams also score {home_row['goals_for_pg']:.1f} goals per game vs "
                    f"{away_row['goals_for_pg']:.1f} away.")

    st.subheader("Does the heat matter?")
    st.caption("Game-day high temperature from the Open-Meteo weather API, at the home team's field.")
    heat = eda.weather_table(g)
    if heat.empty:
        st.info("No weather for these settings.")
    else:
        st.altair_chart(
            alt.Chart(heat).mark_bar(size=50).encode(
                x=alt.X("heat:N", sort=list(heat["heat"]), title="Game-day high", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("goals_per_game:Q", title="Goals per game (both teams)"),
                color=alt.value(US_COLOR),
                tooltip=[alt.Tooltip("heat:N", title="High"), alt.Tooltip("goals_per_game:Q", format=".2f",
                         title="Goals per game"), alt.Tooltip("games:Q", title="Team-games")],
            ).properties(height=260),
            width="stretch")
        most = heat.loc[heat["goals_per_game"].idxmax()]
        fewest = heat.loc[heat["goals_per_game"].idxmin()]
        st.info(f"**Takeaway:** the most goals come on {most['heat']} days ({most['goals_per_game']:.1f} per game) "
                f"and the fewest on {fewest['heat']} days ({fewest['goals_per_game']:.1f}). The smallest group has "
                f"only {heat['games'].min()} team-games, so treat this as a hint, not a rule.")

# =====================================================================
# 5. PLAYERS
# =====================================================================
with tab_players:
    # cross-check every player with his team's 2026 roster (back next season / leaving / gone)
    STATUS_ICONS = {"Back next season": "✅ Back next season", "Leaving after 2026": "🎓 Leaving after 2026",
                    "Gone": "❌ Gone", "No roster": "-"}
    STATUS_COLORS = alt.Scale(domain=["Back next season", "Leaving after 2026", "Gone"],
                              range=[NAVY, GOLD, OTHER_COLOR])
    all_players = eda.add_status(players, rosters) if not rosters.empty else players.assign(status="No roster")

    st.subheader("Player leaderboard")
    pc0, pc1, pc2, pc3 = st.columns([1, 1.3, 1.3, 1.6])
    season_options = sorted(all_players["season"].unique(), reverse=True) + ["All seasons combined"]
    season_pick = pc0.selectbox("Season", season_options)
    if season_pick == "All seasons combined":
        # one row per player: add up his seasons (so nobody shows up twice)
        latest = all_players.sort_values("season").groupby(["team", "player"]).last()
        totals = all_players.groupby(["team", "player"])[["games", "goals", "assists", "points", "shots", "sog"]].sum()
        pl = totals.join(latest[["team_name", "status", "season"]]).reset_index()
        pl["season"] = "all"
    else:
        pl = all_players[all_players["season"] == season_pick]
    team_pick = pc1.selectbox("Team", ["All teams"] + list(eda.TEAM_NAMES.values()), index=1 + list(eda.TEAM_NAMES).index(us))
    stat_names = {"Goals": "goals", "Assists": "assists", "Points (2 per goal, 1 per assist)": "points",
                  "Shots": "shots", "Shots on target": "sog", "Games played": "games"}
    stat_pick = pc2.selectbox("Stat", list(stat_names))
    col = stat_names[stat_pick]
    show = pc3.radio("Show", ["Everyone", "Only players back next season"], horizontal=True)
    if team_pick != "All teams":
        pl = pl[pl["team_name"] == team_pick]
    if show != "Everyone":
        pl = pl[pl["status"] == "Back next season"]
    top = pl.sort_values(col, ascending=False).head(10).copy()
    if top.empty or top[col].max() == 0:
        st.info("No players with this stat for these settings.")
    else:
        top["label"] = top["player"] if team_pick != "All teams" else top["player"] + " (" + top["team_name"] + ")"
        st.altair_chart(
            alt.Chart(top).mark_bar().encode(
                x=alt.X(f"{col}:Q", title=stat_pick),
                y=alt.Y("label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=250)),
                # bar color = is he back next season? (from the 2026 rosters)
                color=alt.Color("status:N", scale=STATUS_COLORS, title="Next season",
                                legend=alt.Legend(orient="bottom")),
                tooltip=[alt.Tooltip("player:N", title="Player"), alt.Tooltip("team_name:N", title="Team"),
                         alt.Tooltip("status:N", title="Next season"),
                         alt.Tooltip("season:O", title="Season"), alt.Tooltip("goals:Q", title="Goals"),
                         alt.Tooltip("assists:Q", title="Assists"), alt.Tooltip("shots:Q", title="Shots"),
                         alt.Tooltip("games:Q", title="Games")],
            ).properties(height=36 * len(top)),
            width="stretch")

    st.subheader("Most clinical finishers")
    st.caption("Goals per shot, for players with at least 15 shots.")
    eff = eda.efficient_shooters(pl)
    if eff.empty:
        st.info("No player has 15+ shots for these settings.")
    else:
        eff["Next season"] = pl.loc[eff.index, "status"].map(STATUS_ICONS)
        eff = eff.drop(columns="season")  # the season is already picked above
        eff = eff.rename(columns={"player": "Player", "team_name": "Team", "season": "Season", "goals": "Goals",
                                  "shots": "Shots", "goals_per_shot": "Goals per shot"})
        # ProgressColumn draws a small bar inside the table cell, so the best finisher stands out
        st.dataframe(eff, hide_index=True, width="stretch", column_config={
            "Goals per shot": st.column_config.ProgressColumn("Goals per shot", format="%.3f", min_value=0,
                                                              max_value=float(eff["Goals per shot"].max()))})

    # --- who is coming back: each team's 2026 goals and assists, split by who returns ---
    st.subheader("Who is coming back next season?")
    st.caption("Each team's 2026 goals and assists, split by whether the player is on the 2026 roster as a "
               "senior or grad student (leaving) or not (back). Returning production is a good early sign "
               "for next season.")
    now = all_players[(all_players["season"] == 2026) & (all_players["status"] != "No roster")]
    if now.empty:
        st.info("Run `python roster.py` to get the 2026 rosters.")
    else:
        now = now.assign(production=now["goals"] + now["assists"])
        back = now.groupby(["team_name", "status"])["production"].sum().reset_index()
        share = (now[now["status"] == "Back next season"].groupby("team_name")["production"].sum()
                 / now.groupby("team_name")["production"].sum() * 100).round(0)
        back["share_back"] = back["team_name"].map(share)
        st.altair_chart(
            alt.Chart(back).mark_bar().encode(
                y=alt.Y("team_name:N", title=None, sort=alt.EncodingSortField("share_back", op="max", order="descending"),
                        axis=alt.Axis(labelLimit=200, labelOverlap=False)),
                x=alt.X("production:Q", stack="normalize", title="Share of 2026 goals + assists",
                        axis=alt.Axis(format="%")),
                color=alt.Color("status:N", scale=STATUS_COLORS, title=None, legend=alt.Legend(orient="bottom")),
                tooltip=[alt.Tooltip("team_name:N", title="Team"), alt.Tooltip("status:N", title="Players"),
                         alt.Tooltip("production:Q", title="Goals + assists"),
                         alt.Tooltip("share_back:Q", title="% coming back")],
            ).properties(height=44 * back["team_name"].nunique()),
            width="stretch")
        st.markdown(f"**{our_name}** brings back about **{share.get(our_name, 0):.0f}%** of its 2026 goals and "
                    "assists. Teams at the bottom of the chart lose the most.")
        with st.expander(f"{our_name} roster check (2026 players)"):
            ours = now[now["team"] == us].sort_values(["production", "games"], ascending=False)
            ours = ours[["player", "class_2026", "status", "games", "goals", "assists", "shots"]].copy()
            ours["status"] = ours["status"].map(STATUS_ICONS)
            st.dataframe(ours.rename(columns={"player": "Player", "class_2026": "Class (2026)", "status": "Next season",
                                              "games": "Games", "goals": "Goals", "assists": "Assists",
                                              "shots": "Shots"}), hide_index=True, width="stretch")

# ---------- footer ----------
st.markdown('<div class="app-foot">Built by Sebastián Pedraza, graduate assistant, New College men\'s soccer · '
            'Data from the athletics websites of the nine Sun Conference schools</div>', unsafe_allow_html=True)
