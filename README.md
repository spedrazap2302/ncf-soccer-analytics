# NCF Soccer Analytics: Scouting the Sun Conference

A Streamlit app for New College of Florida men's soccer. Pick a Sun Conference opponent and the app shows how likely New College is to win, what the opponent is good and bad at, when they score and concede, the players to watch, and a game plan. A local AI model can also write a short scouting report from those numbers.

**Live app:** [ncf-soccer-analytic-6vekkn85epmgvhte2uniz6.streamlit.app](https://ncf-soccer-analytic-6vekkn85epmgvhte2uniz6.streamlit.app/)

![Scout an opponent](assets/screenshots/scout.png)

## What's in the app

- **Scout an opponent:** win, tie and loss chances for home, away or neutral games, the most likely score, strengths and weaknesses, goal timing, recent form, who to watch (and whether they return next season), a game plan, and the AI scouting report.
- **Schedule:** a tracker for the coming season (record, conference points, the next game with its win chance, every result) and the games and results of every past season. It reads the schedule from gomightybanyans.com on its own once it's posted (checked every 6 hours). Before that, run `python schedule.py` to make `data/schedule/ncf_<season>_manual.csv` and type the games in. `python schedule.py 2026` reads a past season, a quick way to check the reading still works.
- **Conference rankings, what wins games and players:** the nine teams side by side, the stats linked to winning, player leaderboards by season, and returning players.

## Data

- **Web scraping:** season stats, game results, box scores and 2026 rosters from the athletics websites of all nine Sun Conference schools (2023 to 2026). No ready-made API has this data, and web scraping was approved by the professor.
- **API:** the Open-Meteo historical weather API (free, no key) for the weather at the home field on every game day.

The result is 631 games, 2,200+ goals with minute, scorer and assist, and 303 players on the 2026 rosters.

## How the win model works

Each team gets an attack and a defense strength from goals scored and allowed, compared with the conference average, with recent games counting more. Those give the expected goals for each side (with a home-field bonus), and a Poisson distribution turns expected goals into the chance of every score.

## Does it work?

For every 2025 and 2026 conference game (92 games, each seen from both teams' side), the model was rebuilt using **only the games played before that day**, like a coach preparing on game week, and its pick was compared with the real result.

| Rule | Picked the right result |
|---|---|
| **The model** | **76%** |
| The team with the better record so far wins | 67% |
| The home team always wins | 49% |

- The model beats both simple rules. Beating "better record wins" is the real test, since that is what a fan would guess.
- **By season it is uneven:** 88% in 2025 but 64% in 2026 (against 61% for "better record wins"). 2026 had far more ties (30% of games, against 4% in 2025), and the model almost never predicts a tie.
- The 76% uses the default "count recent games more" setting (a game loses half its weight after a year). With every game counted the same, the model gets 74%. The one-year setting was chosen after looking at these same seasons, so 74% to 76% is the fair range to quote.

I also tested a few changes to the model on 2025 and checked them on 2026: pulling small samples toward the average, using shots on target as well as goals, and boosting the chance of a tie. None of them did better on both seasons, so the model stays simple.

## The LLM part

The app turns the scouting numbers into a short facts sheet, and Qwen2.5-1.5B-Instruct (run locally with Hugging Face transformers, no API key) writes it up as a report with three parts: Overview, Their threats, and How we win. The model only sees the facts sheet and uses a low temperature (0.2) so it sticks to the numbers. The model is about 3 GB, so the report only works on a laptop; the online app hides the button.

## Files

| File | What it does |
|---|---|
| `app.py` | The Streamlit app |
| `scraper.py` | Scrapes season stats and results from each school's site |
| `boxscores.py` | Scrapes every box score (goal times, scorers, shots, fouls) |
| `roster.py` | Scrapes the 2026 rosters with class year |
| `weather.py` | Gets game-day weather from the Open-Meteo API |
| `get_logos.py` | Downloads each team's logo |
| `clean.py` | Cleans and joins everything into `data/clean/` |
| `eda.py` | Exploratory analysis: descriptive stats, missing data, outliers, correlations |
| `scouting.py` | Win model, strengths and weaknesses, game plan, season review, backtest |
| `llm.py` | Builds the facts sheet and runs Qwen for the AI report |

## How to run it

Install Python 3, then in the project folder:

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Optional, for the AI report: `pip install -r requirements-llm.txt`

The cleaned data is already in the repo, so the app runs right away. To collect fresh data, run `scraper.py`, `boxscores.py`, `roster.py`, `weather.py` and then `clean.py` (the box scores take about 20 minutes).

## Limits

- Each team plays about 20 conference games over two seasons, so the best and worst teams are clear but the middle of the table is hard to separate.
- The model almost never predicts a tie, which hurts in a season with many ties.
- Some stats only exist where a box score was posted, and New College has no 2023 conference games.

## AI acknowledgment

I used Claude (Anthropic) as a coding assistant throughout the project: to plan the steps, debug code, and improve my own code, and later to polish the app and README for my portfolio. Inside the app, the open-source Qwen2.5-1.5B-Instruct model writes the scouting reports.

## Author

Sebastián Pedraza, Programming for Data Science, New College of Florida, Fall 2026
