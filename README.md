# The Brown Streak (formerly Pitch Oracle)

Home, draw and away chances for every match in 37 football leagues plus 6 extra leagues from ESPN, with an Auto bet tracker (singles, 6-fold accas and goals) and a bet log. The whole app is `index.html`, with the data built in. Open it in any browser, including Safari on iPhone.

## Keeping it up to date
A GitHub Actions job (`.github/workflows/update-data.yml`) downloads the latest results and fixtures from football-data.co.uk into `data/` every 3 hours. The page reads those files each time it's opened, then rebuilds the tables and picks.

Fresh prices for upcoming matches come from ESPN every two hours (`.github/workflows/update-live-odds.yml`).

The same job builds 6 extra leagues that football-data.co.uk doesn't cover (Saudi Pro League, A-League Men, Brasileirão Série B, Colombia, Chile and the Women's Super League) from ESPN's results and fixtures (`tools/espn_leagues.py` → `data/espn_leagues.json`). They're labelled "new" in the app for their first four weeks. ESPN has no Bet365 prices, so their picks show in the lists and Today's movements but don't count in the Auto bet tracker or the 6-fold accas. Cup games are left out everywhere.

## On an iPhone
Open the link in Safari, tap **Share**, then **Add to Home Screen**. It then opens full-screen like an app.

Data: football-data.co.uk. For fun, not for staking money.
