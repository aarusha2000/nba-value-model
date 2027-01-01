<a id="readme-top"></a>

<div align="center">
  <h1>🏀 Tipoff</h1>
  <p>
    An NBA analytics model that values every player and predicts every team's wins
    <br />
    <a href="https://aarusha2000.github.io/nba-value-model/"><strong>See the live site »</strong></a>
    <br />
    <br />
    <a href="https://aarusha2000.github.io/nba-value-model/#predictions">Win Predictions</a>
    &middot;
    <a href="https://aarusha2000.github.io/nba-value-model/#players">Player Values</a>
    &middot;
    <a href="https://aarusha2000.github.io/nba-value-model/#method">How It Works</a>
    &middot;
    <a href="https://github.com/aarusha2000/nba-value-model/issues">Report a Bug</a>
  </p>
</div>

<details>
  <summary>Table of Contents</summary>
  <ol>
    <li><a href="#about-the-project">About The Project</a>
      <ul>
        <li><a href="#how-good-is-it">How Good Is It?</a></li>
        <li><a href="#why-i-built-it">Why I Built It</a></li>
        <li><a href="#how-it-works">How It Works</a></li>
        <li><a href="#built-with">Built With</a></li>
      </ul>
    </li>
    <li><a href="#results">Results</a></li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#whats-inside">What's Inside</a></li>
    <li><a href="#contact">Contact</a></li>
    <li><a href="#acknowledgments">Acknowledgments</a></li>
  </ol>
</details>

## About The Project

Tipoff is an NBA analytics model built on 12 seasons of stats, lineups and salaries. It rates every player, then uses those ratings to answer three questions:

| Question | What Tipoff does |
|---|---|
| **How many games will each team win?** | Predicts wins for all 30 teams before the season, then updates every morning as games are played. You can replay any day since 2016. |
| **What is each player worth?** | Turns a player's impact into dollars and compares it with his salary, to show who is underpaid and overpaid. |
| **Which kinds of players are hardest to replace?** | Sorts players into six roles by how they play, then measures how many wins a team loses without each one. |

**Win predictions**

[![Predicted wins for the top teams this season](docs/predictions.png)](https://aarusha2000.github.io/nba-value-model/#predictions)

**Player values**

[![Most underpaid and overpaid players of 2025-26](docs/preview.png)](https://aarusha2000.github.io/nba-value-model/#players)

### How Good Is It?

Over 10 seasons, Tipoff's preseason predictions come **within half a win per team of Vegas's accuracy**, using only public data. It beat Vegas in 3 of those seasons. [See the results](#results).

### Why I Built It

I'm a Celtics fan, and Jayson Tatum gets a lot of hate in the media. I wanted to know what a player like him is worth, so I built a model that puts a number on it. It has Tatum underpaid in all 8 seasons where he played at least 40 games. Once I could rate every player, I used the ratings to predict team wins and tested them against Vegas.

### How It Works

1. **Rate each player** from his stats and from how his team does with him on the court.
2. **Adjust for teammates** using about 180,000 five-man lineups.
3. **Sort players into six roles** by how they play. The model never sees a listed position.
4. **Price a win.** Teams paid about $6.8M for each win in 2025-26.
5. **Compare** what each player was worth with what he was paid.
6. **Predict team wins** from the roster's ratings and last year's record.

The [How it works](https://aarusha2000.github.io/nba-value-model/#method) page walks through each step with one player.

### Built With

[![Python](https://img.shields.io/badge/Python-000000?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/) ![SQL](https://img.shields.io/badge/SQL-000000?style=for-the-badge) [![Databricks](https://img.shields.io/badge/Databricks-000000?style=for-the-badge&logo=databricks&logoColor=white)](https://www.databricks.com/) [![scikit-learn](https://img.shields.io/badge/scikit--learn-000000?style=for-the-badge&logo=scikitlearn&logoColor=white)](https://scikit-learn.org/) [![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-000000?style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/features/actions) [![JavaScript](https://img.shields.io/badge/JavaScript-000000?style=for-the-badge&logo=javascript&logoColor=white)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Results

How many wins each prediction missed by, per team, over 10 seasons (2016-17 to 2025-26). Lower is better.

| Prediction | Average miss |
|---|---|
| Repeat last year's record | 8.45 |
| **Tipoff** | **7.08** |
| Vegas | 6.61 |

**Vegas is a hard benchmark.** Sportsbooks have money riding on these lines, so they work to get them right. Tipoff uses only free, public data and closes about three quarters of the gap between repeating last year's record and Vegas. It beat Vegas outright in 3 of the 10 seasons.

To keep the test fair, I hid each season from the model before predicting it.

### Where It Falls Short

- **Defense is hard to see.** The model has Jaden McDaniels overpaid by $20.3M in 2025-26, and I think that's too harsh. He guards the other team's best scorer, and box scores miss most of that.
- **Some teammates are hard to separate** because they almost always play together.
- **My rosters have a small head start.** They use the first 30 days of each season, and Vegas sets its lines before opening night.
- **This season's preseason predictions came late.** I locked them on December 26, 2026, with rosters from the first 30 days and nothing from this season's results.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Usage

You don't need to install anything to explore it. [Open the site](https://aarusha2000.github.io/nba-value-model/).

To work with the numbers yourself, install two packages:

```sh
pip install pandas requests
```

Then load the data in Python:

```python
import pandas as pd, requests

data = requests.get("https://aarusha2000.github.io/nba-value-model/data.json").json()
columns = ["player", "role", "games", "salary_millions", "underpaid_by_millions", "rookie_deal"]
players = pd.DataFrame(data["values"]["2025-26"], columns=columns)

print(players.sort_values("underpaid_by_millions", ascending=False).head(10))
```

A negative number means he was overpaid.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## What's Inside

| Files | What they do |
|---|---|
| `pull_*.py`, `fix_player_bio.py` | Download the raw data |
| `00_setup` to `04_gold` | Clean and join the tables |
| `05_roles` | Sort players into roles |
| `06_impact_model`, then `13_on_off` | Rate players, then adjust for lineups |
| `07_team_wins`, `09_vegas_benchmark` | Predict wins and compare with Vegas |
| `08_value_model` | Turn ratings into dollars |
| `10_live_update`, `11_daily_predictions` | Update predictions as the season goes on |
| `daily_update.py` | Adds last night's results each morning, run by GitHub Actions |
| `auto_refresh.py`, `refresh_season.py`, `14_refresh` | Refresh player values each week, from my laptop to Databricks to the site |
| `docs/` | The website |

Records and win predictions update every morning. Player values update about once a week, because NBA.com blocks cloud servers and that step has to start from my laptop. Both jobs check the new numbers before they publish. If something looks wrong, the site keeps the last good version.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Contact

Aarush Arun, Statistics and Analytics and Computer Science at UNC-Chapel Hill.

Think I'm wrong about your favorite player? Email me at [aaarun@unc.edu](mailto:aaarun@unc.edu) or [open an issue](https://github.com/aarusha2000/nba-value-model/issues).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Acknowledgments

- NBA.com stats, through [nba_api](https://github.com/swar/nba_api)
- Salaries from ESPN and [Basketball-Reference](https://www.basketball-reference.com/)
- Vegas win totals from Basketball-Reference
- Daily scores from ESPN
- README layout from [Best-README-Template](https://github.com/othneildrew/Best-README-Template)

Not affiliated with the NBA.
