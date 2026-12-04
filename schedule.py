# Season schedule for New College men's soccer, read from the schedule page on gomightybanyans.com.
#
# How it works, step by step:
# 1. Open https://gomightybanyans.com/sports/mens-soccer/schedule. That page has a "season" dropdown
#    listing every season the site has (2026, 2025, 2024-25, ...).
# 2. Look in that dropdown for the season we want (for example 2027). If it isn't there yet, the
#    schedule hasn't been posted, so we return an empty table and the app says "not posted yet".
# 3. If it is there, open that season's page and read every game: date, opponent, home/away,
#    place, and the result once the game has been played.
#
# Until the website has the schedule, you can type it into data/schedule/ncf_<season>_manual.csv
# (run `python schedule.py` once and it creates that file with the right column names for you).
#
# Run it with: python schedule.py         (checks the website for the coming season and saves what it finds)
#          or: python schedule.py 2026    (any season the website has, handy to test that the reading works)
import os
import sys  # built-in: reads the season typed after the file name
import re  # built-in: "regular expressions", a mini language for finding patterns in text
from datetime import date

import pandas as pd
import requests
# lxml reads a web page into a tree of tags, so we can ask for "every <li> with this class"
# instead of searching the raw text. pandas.read_html (used in scraper.py) only reads <table>s,
# and the schedule page is built from lists, not tables, so we need lxml here.
from lxml import html as lxml_html

BASE = "https://gomightybanyans.com"
SCHEDULE_URL = f"{BASE}/sports/mens-soccer/schedule"
HEADERS = {"User-Agent": "Mozilla/5.0"}
FOLDER = "data/schedule"

# the schedule writes full school names ("Warner University (Fla.)", "SCAD-Savannah"),
# so we look for a key word in the name to know if it's a Sun Conference team
CONF_WORDS = {"keiser": "keiser", "st. thomas": "stthomas", "scad": "scad", "southeastern": "southeastern",
              "florida memorial": "fmu", "webber": "webber", "ave maria": "avemaria", "warner": "warner"}

# the columns every schedule table has, whether it came from the website or the manual file
COLUMNS = ["date", "time", "opponent", "opp_key", "home_away", "location", "conference_game",
           "note", "status", "result", "goals_for", "goals_against", "logo"]


def tracker_season(today=None):
    # which season the tracker should follow: the fall season of this year,
    # except in December, when this season is over and next year's is the one to get ready for
    today = today or date.today()
    return today.year + 1 if today.month == 12 else today.year


def conference_key(opponent):
    # "No. 11 Keiser University" -> "keiser"; None if it's not a Sun Conference team
    name = str(opponent).lower()
    for word, key in CONF_WORDS.items():
        if word in name:
            return key
    return None


def get_page(url):
    # download one page; None if the site is down or the internet is off
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
    except requests.RequestException:
        return None
    if response.status_code != 200:
        return None
    return response.text


def has_class(name):
    # XPath (lxml's search language) has no "has this class" test, so this builds one:
    # it checks if `name` is one of the words in the tag's class="..." attribute
    return f"contains(concat(' ', normalize-space(@class), ' '), ' {name} ')"


def text_of(node, xpath):
    # all the text inside the first tag that matches, with the extra spaces removed
    found = node.xpath(xpath)
    if not found:
        return ""
    return " ".join(found[0].text_content().split())


def season_links(page):
    # the season dropdown: {"2026": "/sports/mens-soccer/schedule/2026", "2024-25": ...}
    tree = lxml_html.fromstring(page)
    links = {}
    # the dropdown is <select id="sidearm-schedule-select-season"> (the class only gets added later
    # by the page's JavaScript, which requests doesn't run), so we look for the id or the class
    for option in tree.xpath(f"//select[@id='sidearm-schedule-select-season' or "
                             f"{has_class('sidearm-schedule-select-season')}]//option"):
        label = option.text_content().strip()
        if label and option.get("value"):
            links[label] = option.get("value")
    return links


def find_season_url(season):
    # the address of a season's schedule page, or None if the site doesn't have that season yet.
    # (Asking for /schedule/2027 directly doesn't work: the site quietly shows the newest season
    # instead, so we check the dropdown.) Labels look like "2026" or "2024-25", so we compare the year.
    page = get_page(SCHEDULE_URL)
    if page is None:
        return None
    for label, link in season_links(page).items():
        if label[:4] == str(season):
            return BASE + link if link.startswith("/") else link
    # backup plan if the dropdown ever changes: the page's own title says which season it shows,
    # like "2026 Men's Soccer Schedule"
    found = re.search(r"(\d{4})(?:-\d{2})? Men's Soccer Schedule", page)
    if found and found.group(1) == str(season):
        return SCHEDULE_URL
    return None


def parse_game(li, season):
    # read one game (one <li> on the page) into a dictionary
    classes = li.get("class", "").split()
    if "sidearm-schedule-home-game" in classes:
        home_away = "home"
    elif "sidearm-schedule-away-game" in classes:
        home_away = "away"
    else:
        home_away = "neutral"

    # the page shows every game twice (a phone layout and a desktop layout), so read only the desktop one
    row = li.xpath(f".//div[{has_class('sidearm-schedule-game-row-desktop')}]")
    row = row[0] if row else li

    # opponent: the link text is the school name; the extra bits like "No. 11" or "RV" are rankings
    links = row.xpath(f".//span[{has_class('sidearm-schedule-game-opponent-name')}]//a")
    if links:
        opponent = " ".join(links[0].text_content().split())
        label = links[0].get("aria-label", "")  # "Keiser University on September 30 7 PM"
    else:
        opponent = text_of(row, f".//span[{has_class('sidearm-schedule-game-opponent-name')}]")
        label = ""

    # date: "Sep 30 (Wed)" has no year, so we add the season's year
    day_text = text_of(row, f".//*[{has_class('sidearm-schedule-game-opponent-date')}]")
    day_text = re.sub(r"\(.*?\)", "", day_text).strip()           # drop "(Wed)"
    game_date = pd.to_datetime(f"{day_text} {season}", format="%b %d %Y", errors="coerce")

    # kick-off time is only written inside the link's label: "... on September 30 7 PM"
    found = re.search(r" on [A-Z][a-z]+ \d{1,2},? (.+)$", label)
    time = found.group(1).strip() if found else ""

    location = " · ".join(s.text_content().strip()
                          for s in row.xpath(f".//div[{has_class('sidearm-schedule-game-location')}]/span")
                          if s.text_content().strip())
    note = text_of(row, f".//div[{has_class('sidearm-schedule-game-opponent-promotion')}]")  # "Quarterfinals"

    # result: "W, 5-0" / "L, 1-2" / "T, 3-3" (our score first), or "Postponed", or empty if not played yet
    result_text = text_of(row, f".//div[{has_class('sidearm-schedule-game-result')}]")
    found = re.match(r"([WLT]),?\s*(\d+)\s*-\s*(\d+)", result_text)
    if found:
        status, result = "Final", found.group(1)
        goals_for, goals_against = int(found.group(2)), int(found.group(3))
    else:
        result, goals_for, goals_against = None, None, None
        lower = result_text.lower()
        status = ("Postponed" if "postpone" in lower else "Canceled" if "cancel" in lower else "Upcoming")

    # conference games have the Sun Conference logo next to them; we also check the opponent's
    # name, because the conference tournament games don't get the logo
    opp_key = conference_key(opponent)
    logo = row.xpath(f".//div[{has_class('sidearm-schedule-game-conference')}]//img")
    conference_game = bool(logo) or opp_key is not None

    # the opponent's logo (the site lazy-loads images: the real address is in data-src,
    # and src holds a gray placeholder called site.png until you scroll to it)
    logo = ""
    for img in li.xpath(f".//div[{has_class('sidearm-schedule-game-opponent-logo')}]//img"):
        src = img.get("data-src") or img.get("src") or ""
        if src and "site.png" not in src:
            logo = BASE + src if src.startswith("/") else src
            break

    return {"logo": logo, "date": game_date, "time": time, "opponent": opponent, "opp_key": opp_key,
            "home_away": home_away, "location": location, "conference_game": conference_game,
            "note": note or ("Conference tournament" if "tourney" in classes else ""),
            "status": status, "result": result, "goals_for": goals_for, "goals_against": goals_against}


def parse_schedule(page, season):
    # every game on a schedule page, as a table
    tree = lxml_html.fromstring(page)
    games = [parse_game(li, season) for li in tree.xpath(f"//li[{has_class('sidearm-schedule-game')}]")]
    return pd.DataFrame(games, columns=COLUMNS)


def fetch_schedule(season):
    # the season's schedule straight from the website (empty table if it isn't posted yet)
    url = find_season_url(season)
    if url is None:
        return pd.DataFrame(columns=COLUMNS)
    page = get_page(url)
    if page is None:
        return pd.DataFrame(columns=COLUMNS)
    return parse_schedule(page, season)


def manual_path(season):
    return f"{FOLDER}/ncf_{season}_manual.csv"


def saved_path(season):
    return f"{FOLDER}/ncf_{season}.csv"


def make_manual_template(season):
    # an empty file with the right column names, for typing the schedule in by hand (Excel works)
    os.makedirs(FOLDER, exist_ok=True)
    path = manual_path(season)
    if not os.path.exists(path):
        pd.DataFrame(columns=["date", "time", "opponent", "home_away", "location",
                              "goals_for", "goals_against"]).to_csv(path, index=False)
    return path


def read_manual(season):
    # the hand-typed schedule. Only date, opponent and home_away are needed; add the score
    # (goals_for = ours, goals_against = theirs) after each game if the website still doesn't have it
    path = manual_path(season)
    if not os.path.exists(path):
        return pd.DataFrame(columns=COLUMNS)
    df = pd.read_csv(path)
    if df.empty:
        return pd.DataFrame(columns=COLUMNS)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for col in ["time", "location", "note", "logo"]:
        df[col] = df[col].fillna("") if col in df else ""
    df["home_away"] = df["home_away"].fillna("home").str.lower().str.strip()
    df["opp_key"] = df["opponent"].map(conference_key)
    df["conference_game"] = df["opp_key"].notna()
    for col in ["goals_for", "goals_against"]:
        df[col] = pd.to_numeric(df[col], errors="coerce") if col in df else None
    played = df["goals_for"].notna() & df["goals_against"].notna()
    df["status"] = played.map({True: "Final", False: "Upcoming"})
    df["result"] = None
    df.loc[played & (df["goals_for"] > df["goals_against"]), "result"] = "W"
    df.loc[played & (df["goals_for"] == df["goals_against"]), "result"] = "T"
    df.loc[played & (df["goals_for"] < df["goals_against"]), "result"] = "L"
    return df[COLUMNS]


def load_schedule(season, live=True):
    # the best schedule we can find, and where it came from:
    # 1) the website right now, 2) the last copy saved by `python schedule.py`, 3) the manual file
    if live:
        df = fetch_schedule(season)
        if not df.empty:
            return df, "website"
    if os.path.exists(saved_path(season)):
        df = pd.read_csv(saved_path(season), parse_dates=["date"])
        if not df.empty:
            return df, "saved"
    df = read_manual(season)
    if not df.empty:
        return df, "manual"
    return df, "none"


if __name__ == "__main__":
    season = int(sys.argv[1]) if len(sys.argv) > 1 else tracker_season()
    print(f"Looking for the {season} schedule on {SCHEDULE_URL} ...")
    games = fetch_schedule(season)
    if games.empty and season != tracker_season():
        print(f"No {season} schedule on the website.")
    elif games.empty:
        path = make_manual_template(season)
        print(f"The {season} schedule isn't on the website yet.")
        print(f"You can type it into {path} in the meantime (date like 2027-08-28, opponent, home/away/neutral).")
    else:
        os.makedirs(FOLDER, exist_ok=True)
        games.to_csv(saved_path(season), index=False)
        played = (games["status"] == "Final").sum()
        print(f"Saved {len(games)} games ({played} played) to {saved_path(season)}")
        print(games[["date", "opponent", "home_away", "status", "result", "goals_for", "goals_against"]].to_string())
