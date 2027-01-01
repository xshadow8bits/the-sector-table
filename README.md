# The Sector Table: autopost

This project makes and posts stock market charts with no manual work.
GitHub runs it on a timer. It gets prices, draws the charts, writes the
captions, and posts to Instagram and a Facebook Page.

## Posting plan (New York time, US market days only)

4 posts a day, all built at about 4:32 PM ET for review on the schedule page:

| Time | Post |
|---|---|
| 5:00 PM ET | Market weather (feed + story) |
| 5:45 PM ET | Chart of the day: the most unusual chart, picked by `choose.py` |
| 6:15 PM ET | One top-25 list: S&P 500, Nasdaq-100, Dow, TSX 60; Friday: the ranking that moved the most |
| 7:00 PM ET | Weekday chart (below) |

| Day | Weekday charts (they take turns, week by week) |
|---|---|
| Monday | Everything board, Distance from the top |
| Tuesday | Podium of the day, Shopping cart index |
| Wednesday | Mood meter, The $1,000 scoreboard |
| Thursday | Streak counter, The year in squares |
| Friday | Is this month usually good?, Sector league table |

cron-job.org starts the workflow at 4:32, 4:50, 5:32, 5:50, 6:17, 6:35, 7:02 and 7:20 PM ET.

### Period videos (last trading day of the period, 7:00 PM ET)

Bar-race videos (Instagram Reels and Facebook videos), 4 per period (one per index):
the top 10 stocks of the period.

| Period | Ends | Steps |
|---|---|---|
| Month | Last trading day of every month | Day by day |
| Quarter | Mar, Jun, Sep, Dec | Week by week |
| Half-year | Jun, Dec | Every two weeks |
| Year | Dec | Month by month |

When periods end on the same day, all of them are posted: Dec 31 has 16 videos.
Code: `yearly.py` (with the NYSE holiday calendar). Member lists: `indexes.json`.

Before you start: in December, refresh the member lists with
`python update_indexes.py` (needs `pip install pandas lxml`), then commit `indexes.json`.

Change the plan in `config.py` (`SCHEDULE`). The script skips market holidays by itself.

## Safety rules built in

- The script posts nothing if prices are missing, old, or show a one-day move
  that is too big to believe (15% for funds, 40% for single stocks).
- The script saves each post right after it succeeds. A crash or a second run
  never posts the same item twice.
- If a post fails, the run turns red and GitHub sends you an email.
  The next run tries only the failed platform again.
- Nothing is posted until you set `POSTING` to `live` (step 12 below).

## Setup: things only you can do

Before you start: you need a GitHub account, an Instagram account, and a Facebook Page.

### A. Instagram and Facebook

1. Open the Instagram app and go to **Settings**.
2. Switch the account to a **Professional account** (Business or Creator).
3. Link the Instagram account to your Facebook Page.

### B. Meta keys

A Meta app is a free developer project that lets a program post for you.

4. Go to developers.facebook.com and create an app of type **Business**.
5. Add the permissions `instagram_basic`, `instagram_content_publish`,
   `pages_show_list`, `pages_read_engagement` and `pages_manage_posts`.
6. Create a long-lived **Page access token** for your Page.
   This is the `META_PAGE_TOKEN`.
7. Find the ID of your Facebook Page. This is the `FB_PAGE_ID`.
8. Find the ID of the Instagram account linked to the Page. This is the `IG_USER_ID`.

Not verified: the exact menu labels in the Meta developer site. Meta changes them often.
If a label is different, send a screenshot and ask for the next step.

### C. GitHub

9. Create a new **public** repository and upload all files from this folder.
   It must be public, so Instagram can fetch the images from it.
10. In the repository, open **Settings > Secrets and variables > Actions**.
11. On the **Secrets** tab, add `META_PAGE_TOKEN`, `IG_USER_ID` and `FB_PAGE_ID`.
12. On the **Variables** tab, add `POSTING` with the value `live`.
    Leave this out for a test: the run then only prints what it would post.

### D. Test

13. Open the **Actions** tab, select **Autopost**, and click **Run workflow**.
    The run posts only if a post is due at that time.

## The timer

GitHub's own timer (the `schedule` in the workflow) is not reliable.
From Nov 30 to Dec 12, 2026 it started only about 2 runs a day, often 5 to 17 hours late.
So the free service cron-job.org starts the workflow at the posting times instead.
GitHub's schedule stays in the workflow as a backup only.

cron-job.org sends this request (4 jobs, New York time, Monday to Friday:
4:32 PM, 4:50 PM, 7:02 PM, 7:20 PM ET):

- Method: `POST`
- URL: `https://api.github.com/repos/xshadow8bits/the-sector-table/actions/workflows/autopost.yml/dispatches`
- Headers: `Accept: application/vnd.github+json`,
  `X-GitHub-Api-Version: 2022-11-28`, `Authorization: Bearer <GitHub key>`
- Body: `{"ref":"main","inputs":{"mode":"post"}}`

The GitHub key is a fine-grained personal access token for this repository only,
with the permission **Actions: Read and write** and nothing else.
GitHub answers `204` when the start works.
The second start of each pair (4:50 PM, 7:20 PM ET) is a retry.
It does nothing if the first start already posted.

Warning: the GitHub key has an end date. Make a new one before it ends,
and paste it into the 4 cron-job.org jobs.

## Try it on your computer

```
python run.py preview weather 2026-11-25
```

The image goes to the `preview` folder and the caption prints on screen.
Jobs: `weather`, `league`, `scoreboard`, `cart`, `distance`, `squares`.

## Files

| File | What it does |
|---|---|
| `config.py` | Brand, hashtags, tickers, posting plan, safety limits |
| `market_data.py` | Gets daily closing prices |
| `posts.py` | Works out the numbers, titles and captions |
| `charts.py` | Draws the images |
| `publish.py` | Posts to Instagram and Facebook |
| `run.py` | Decides what is due, builds it, posts it, records it |
| `.github/workflows/autopost.yml` | The GitHub timer |

## Known limits

- Prices come from Yahoo Finance's free feed. Yahoo allows personal use only.
  Move to a licensed data provider before the account earns money.
  Only `fetch_series()` in `market_data.py` must change.
- X and TikTok are not included yet. X charges for its posting API.
  TikTok must approve an app before it can post publicly.
- Stories use a 1080 x 1920 version of the feed picture (`story_image` in `posts.py`).
- Finished videos go in `docs/videos/` (NAME.mp4 and NAME.jpg as the cover) with one entry in `videos.json` (date, time, caption). They go out on that date, also on weekends.

## The 3D glass look

`config.py` BRAND theme `glass3d` draws the daily posts with `glass3d.py` (data) and `studio/` (three.js in
headless Chrome). Set up once: `cd studio && npm ci --ignore-scripts && node node_modules/playwright-core/cli.js install chromium-headless-shell`.
If a 3D picture fails, the post uses the flat glass look and the run shows a warning. Theme `glass` switches back.
Font: Inter Tight (SIL Open Font License, `studio/fonts/OFL.txt`).

## Schedule page

`docs/index.html` (GitHub Pages) shows what was posted, what waits for review and what is planned.
All posts of a day are built at `BUILD_AT` and go out at their own `time`. The page's buttons open
pre-filled GitHub issues (approve, hold, release, feedback); see `review.py`. No answer means the post goes out.
