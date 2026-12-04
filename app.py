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
logo_html = ""
if os.path.exists("assets/logos/ncf.png"):
    with open("assets/logos/ncf.png", "rb") as f:
        logo_html = f'<img src="data:image/webp;base64,{base64.b64encode(f.read()).decode()}" height="64">'
st.markdown(f"""
<div style="background:{NAVY}; border-bottom:5px solid {GOLD}; border-radius:10px;
            padding:14px 22px; display:flex; align-items:center; gap:18px; margin-bottom:8px;">
  {logo_html}
  <div>
    <div style="color:{GOLD}; font-size:0.85rem; font-weight:700; letter-spacing:2px;">MIGHTY BANYANS MEN'S SOCCER</div>
    <div style="color:white; font-size:1.9rem; font-weight:800; line-height:1.2;">Sun Conference Scouting</div>
    <div style="color:#d9d2bd; font-size:0.9rem;">How likely {our_name} is to win, what the opponent is good at,
      and how to play them. Built from 600+ games scraped from the 9 conference schools' websites (2023 to 2026).</div>
  </div>
</div>""", unsafe_allow_html=True)

tab_scout, tab_schedule, tab_conf, tab_wins, tab_players = st.tabs(
    ["🔍 Scout an opponent", "📅 Schedule", "🏆 Conference rankings", "💡 What wins games", "⚽ Players"])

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

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Chance to win", f"{chances['Win']:.0f}%")
    m2.metric("Chance to tie", f"{chances['Tie']:.0f}%")
    m3.metric("Chance to lose", f"{chances['Loss']:.0f}%")
    m4.metric("Expected score", f"{our_xg:.1f} – {their_xg:.1f}")

    bar = pd.DataFrame({"Result": list(chances), "Chance": [round(v, 1) for v in chances.values()],
                        "game": ""})
    st.altair_chart(
        alt.Chart(bar).mark_bar(height=34).encode(
            x=alt.X("Chance:Q", stack="normalize", axis=None),
            y=alt.Y("game:N", axis=None),
            color=alt.Color("Result:N", scale=RESULT_COLORS, legend=alt.Legend(orient="bottom", title=None)),
            order=alt.Order("order:Q"),
            tooltip=["Result", alt.Tooltip("Chance:Q", format=".0f", title="Chance (%)")],
        ).transform_calculate(order="indexof(['Win','Tie','Loss'], datum.Result)").properties(height=60),
        width="stretch")
    scores = ", ".join(f"**{a}-{b}** ({p:.0f}%)" for a, b, p in sc.likely_scores(our_xg, their_xg))
    st.markdown(f"Most likely final scores: {scores}")

    # --- head to head ---
    h2h = sc.head_to_head(games, us, opp)
    st.subheader("Past meetings")
    if h2h.empty:
        st.info(f"{our_name} hasn't played {opp_name} in our data.")
    else:
        w, t, l = [(h2h["result"] == r).sum() for r in ["W", "T", "L"]]
        st.markdown(f"**{w} W, {t} T, {l} L** in {len(h2h)} games "
                    f"(goals {h2h['goals_for'].sum()}–{h2h['goals_against'].sum()}).")
        show = h2h.rename(columns=GAME_LABELS)
        show["Date"] = show["Date"].dt.strftime("%b %d, %Y")
        show["Where"] = show["Where"].str.title()
        show["Result"] = show["Result"].map({"W": "Win", "T": "Tie", "L": "Loss"})
        st.dataframe(show, hide_index=True, width="stretch")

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
    s1, s2 = st.columns(2)
    with s1:
        st.markdown(f"#### 💪 What {opp_name} is good at")
        if not strong:
            st.write("Nothing stands out: they are not top 3 in the conference in any stat.")
        for label, rank, value in strong:
            avg = prof[{v: k for k, v in sc.LABELS.items()}[label]].mean()
            st.success(f"**{label}**: {value:.1f} · {sc.rank_words(label, rank, total)} "
                       f"(conference average {avg:.1f})")
    with s2:
        st.markdown(f"#### 🎯 Where {opp_name} is weak")
        if not weak:
            st.write("No clear weakness: they are not bottom 3 in the conference in any stat.")
        for label, rank, value in weak:
            avg = prof[{v: k for k, v in sc.LABELS.items()}[label]].mean()
            st.error(f"**{label}**: {value:.1f} · {sc.rank_words(label, rank, total)} "
                     f"(conference average {avg:.1f})")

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
        st.dataframe(d.reset_index().rename(columns={"index": "Player"}), hide_index=True, width="stretch")

    # --- game plan ---
    st.subheader("📋 Game plan")
    st.caption("Only differences that are clear (about 10% or more from the conference average) make the list.")
    plan = sc.game_plan(prof, us, opp, timing, games=games, danger=danger)
    plan_cols = st.columns(2)
    for i, (section, tips) in enumerate(plan.items()):
        with plan_cols[i % 2].container(border=True):
            st.markdown(f"**{section}**")
            for tip in tips:
                st.markdown(f"- {tip}")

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
RESULT_WORDS = {"W": "Win", "T": "Tie", "L": "Loss"}
RESULT_ICONS = {"W": "✅", "T": "➖", "L": "❌"}
STRIP_COLORS = alt.Scale(domain=["Win", "Tie", "Loss", "Not played yet"],
                         range=["#2e9e5b", "#9aa3ad", "#d64545", "#e8e3d3"])


def season_metrics(sched):
    # the four numbers at the top: record, conference record, conference points, goals
    played = sched[sched["result"].isin(["W", "T", "L"])]
    conf = played[played["conference_game"]]

    def record(df):
        # written win-loss-tie, the way the athletics website shows it
        return "-".join(str((df["result"] == r).sum()) for r in ["W", "L", "T"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Record (W-L-T)", record(played) if len(played) else "0-0-0")
    c2.metric("Conference (W-L-T)", record(conf) if len(conf) else "0-0-0")
    c3.metric("Conference points", int(conf["result"].map({"W": 3, "T": 1, "L": 0}).sum()),
              help="3 for a win, 1 for a tie")
    c4.metric("Goals scored – allowed",
              f"{int(played['goals_for'].sum())} – {int(played['goals_against'].sum())}" if len(played) else "0 – 0")


def results_strip(sched):
    # one colored square per game, in order: a quick look at how the season is going
    strip = sched.reset_index(drop=True).copy()
    strip["n"] = strip.index + 1
    strip["Result"] = strip["result"].map(RESULT_WORDS).fillna("Not played yet")
    strip["letter"] = strip["result"].fillna("")
    strip["Date"] = strip["date"].dt.strftime("%b %d").fillna("TBA")
    strip["Score"] = strip.apply(lambda r: f"{int(r['goals_for'])}-{int(r['goals_against'])}"
                                 if pd.notna(r["result"]) else "", axis=1)
    strip["row"] = ""  # every square on the same line
    base = alt.Chart(strip).encode(
        x=alt.X("n:O", title=None, axis=None),
        y=alt.Y("row:N", title=None, axis=None),
        tooltip=["Date", alt.Tooltip("opponent:N", title="Opponent"), "Result", "Score"])
    squares = base.mark_rect(cornerRadius=4, stroke="white", strokeWidth=3).encode(
        color=alt.Color("Result:N", scale=STRIP_COLORS, legend=None))  # the W/T/L letters say it already
    letters = base.mark_text(color="white", fontWeight="bold").encode(text="letter:N")
    st.altair_chart((squares + letters).properties(height=56), width="stretch")


def schedule_table(sched, extra=None):
    # the game list, written the way a coach reads a schedule
    rows = []
    for _, r in sched.iterrows():
        where = {"home": "vs", "away": "at", "neutral": "vs"}.get(r["home_away"], "vs")
        if r["result"] in RESULT_ICONS:
            result = f"{RESULT_ICONS[r['result']]} {r['result']} {int(r['goals_for'])}-{int(r['goals_against'])}"
        elif r["status"] in ["Postponed", "Canceled"]:
            result = r["status"]
        else:
            result = r["time"] or "Time TBA"
        row = {"Date": r["date"].strftime("%a, %b %d") if pd.notna(r["date"]) else "TBA",
               "Opponent": f"{where} {r['opponent']}" + (" (neutral site)" if r["home_away"] == "neutral" else ""),
               "Sun Conference": "⭐" if r["conference_game"] else "",
               "Result / time": result}
        # only show the Place and Note columns if at least one game has them
        if (sched["location"].fillna("") != "").any():
            row["Place"] = r["location"] if pd.notna(r["location"]) else ""
        if (sched["note"].fillna("") != "").any():
            row["Note"] = r["note"] if pd.notna(r["note"]) else ""
        for col, label in (extra or {}).items():
            row[label] = r[col]
        rows.append(row)
    # tall enough to show every game without scrolling inside the table
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=35 * (len(rows) + 1) + 3)


def chances_for(r):
    # the model's chances for an upcoming conference game (from the Scout tab's ratings)
    if r["opp_key"] not in prof.index or r["status"] != "Upcoming":
        return None
    venue = r["home_away"] if r["home_away"] in ["home", "away"] else "neutral"
    return sc.result_chances(*sc.expected_goals(g, prof, us, r["opp_key"], venue))


with tab_schedule:
    season_now = sch.tracker_season()
    # past seasons come from the box scores we already scraped (games.csv)
    ours_all = games[games["team"] == us].copy()
    past = sorted([s for s in ours_all["season"].unique() if s != season_now], reverse=True)
    options = [f"{season_now} season"] + [str(s) for s in past]
    pick = st.radio("Season", options, horizontal=True, label_visibility="collapsed")

    if pick == options[0]:
        # ---------------- this season: the live tracker ----------------
        sched, source = get_schedule(season_now)
        st.subheader(f"{season_now} season tracker")
        if source == "none":
            st.info(f"The {season_now} schedule isn't on gomightybanyans.com yet. This tab checks the website "
                    "every few hours and fills in by itself once it's posted, with results added after each game.")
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
            st.caption({"website": "Live from gomightybanyans.com. Checked again every 6 hours, so new results "
                                   "show up on their own.",
                        "saved": "From the last copy saved by `python schedule.py` (the website couldn't be reached).",
                        "manual": f"From the hand-typed file `{sch.manual_path(season_now)}`. The app switches to "
                                  "the website by itself once the schedule is posted there."}[source])
            if source == "website" and st.button("🔄 Check the website again now"):
                get_schedule.clear()  # forget the saved copy so the next run downloads it again
                st.rerun()
            sched = sched.sort_values("date").reset_index(drop=True)
            season_metrics(sched)
            results_strip(sched)

            # --- next game ---
            today = pd.Timestamp.today().normalize()
            upcoming = sched[(sched["status"] == "Upcoming") & (sched["date"] >= today)]
            if upcoming.empty:
                st.success("No games left on the schedule. That's the season!")
            else:
                nxt = upcoming.iloc[0]
                days = (nxt["date"] - today).days
                when = "today" if days == 0 else "tomorrow" if days == 1 else f"in {days} days"
                where = {"home": "at home", "away": "away", "neutral": "at a neutral site"}[nxt["home_away"]]
                with st.container(border=True):
                    st.markdown(f"#### Next game: {nxt['opponent']}, {when}")
                    st.markdown(f"{nxt['date'].strftime('%A, %B %d')}" + (f" · {nxt['time']}" if nxt["time"] else "")
                                + f" · {where}" + (f" · {nxt['location']}" if nxt["location"] else ""))
                    chances = chances_for(nxt)
                    if chances:
                        st.markdown(f"Model: **{chances['Win']:.0f}%** win · {chances['Tie']:.0f}% tie · "
                                    f"{chances['Loss']:.0f}% loss")
                        def pick_next(team=nxt["opp_key"], venue=nxt["home_away"]):
                            # runs when the button is clicked, before the page redraws: picks this
                            # opponent and venue in the Scout tab so the report is ready there
                            st.session_state["opp"] = team
                            st.session_state["venue"] = venue.title()
                            st.session_state["scout_ready"] = True

                        st.button(f"Get the {SHORT_NAMES[nxt['opp_key']]} scouting report ready", type="primary",
                                  on_click=pick_next)
                        if st.session_state.pop("scout_ready", False):
                            st.success("Done. Open the **🔍 Scout an opponent** tab at the top.")
                    else:
                        st.caption("Not a Sun Conference team, so there's no scouting report for them.")

            # --- every game, with the model's chances for the conference games still to play ---
            st.markdown("#### All games")
            sched["Win chance"] = [f"{c['Win']:.0f}%" if c else "" for c in sched.apply(chances_for, axis=1)]
            schedule_table(sched, extra={"Win chance": "Win chance"} if sched["Win chance"].any() else None)
    else:
        # ---------------- a past season, from our scraped data ----------------
        season = int(pick)
        past_games = ours_all[ours_all["season"] == season].sort_values("date").copy()
        past_games["status"], past_games["time"], past_games["location"], past_games["note"] = "Final", "", "", ""
        st.subheader(f"{season} season")
        if not past_games["conference_game"].any():
            st.caption("New College wasn't in the Sun Conference yet, so none of these count as conference games.")
        season_metrics(past_games)
        results_strip(past_games)
        schedule_table(past_games, extra={"shots_for": "Shots", "shots_against": "Shots allowed",
                                          "sog_for": "On target", "sog_against": "On target allowed"})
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
    st.altair_chart(
        alt.Chart(rank_df).mark_bar().encode(
            x=alt.X("value:Q", title=stat_label),
            y=alt.Y("team_name:N", sort="x" if lower_better else "-x", title=None, axis=alt.Axis(labelLimit=250)),
            color=alt.Color("highlight:N", scale=alt.Scale(domain=[our_name, "Other teams"],
                                                           range=[US_COLOR, OTHER_COLOR]), legend=None),
            tooltip=[alt.Tooltip("team_name:N", title="Team"), alt.Tooltip("value:Q", title=stat_label, format=".2f"),
                     alt.Tooltip("games:Q", title="Games")],
        ).properties(height=330),
        width="stretch")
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
        st.dataframe(eff, hide_index=True, width="stretch")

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
