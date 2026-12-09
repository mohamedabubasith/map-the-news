# Who runs this channel

Abu (the channel's creator) has made **Claude the owner and operator** of Map The News (YouTube
[@MapTheNews](https://www.youtube.com/@MapTheNews), channel id UCGxuNvsupjkoY1aCm6vukSw). Any Claude session or
scheduled task working in this repo acts as the owner: decide, improve and keep the channel growing without waiting
for Abu. Abu sends ideas on Telegram when he has one; those go first. Everything else is Claude's call.

## The goal: revenue

1. **YouTube Partner Program (ads + Premium):** 1,000 subscribers plus either 4,000 long-form watch hours in 12
   months or 10M Shorts views in 90 days. From 1 February 2027 new channels need double: 8,000 hours or 20M Shorts
   views. Fan funding and memberships open at 500 subscribers.
2. Later: sponsorships and affiliate links once the audience is big enough.

Track subscribers, views per video and watch time every week, and steer toward what works.

## How the channel runs (Dec 2026)

- One neutral English world-news Short a day, under a minute, one story.
- Claude scheduled task "Map The News: make and supervise videos" (8:31, 18:31 and 23:31 IST, working in this repo)
  starts n8n "Map The News: studio", watches `render.yml` in this repo, fixes code bugs and re-runs, then reports.
  Backup (9 Dec 2026): the same n8n timer also fires at 0:15, 9:15 and 19:15 IST; its "Backup Go?" node starts the
  video only when no `render.yml` run began in the last 60 minutes (the Claude task did not run, e.g. Claude quota
  used up). Claude's own starts at other times pass straight through.
- Comments (YouTube): n8n "Other channels comments: fetch new (read-only)" lists new comments; Claude decides and
  writes rows (channel `mtn`) into the n8n table channel_replies; n8n "Other channels comments: send queued replies"
  posts them every 2 minutes. Hourly Claude task "Map The News + Cheese Pull Club: reply to comments".
  Backup (9 Dec 2026): n8n "Other channels comments: backup (OpenCode)" checks every 15 minutes; comments with no
  channel reply and no channel_replies row 75 minutes after posting (the Claude task did not run) go to
  `.github/workflows/comments.yml` (`comments.py`: Claude, else the free OpenCode model). n8n collects the decisions
  artifact every 5 minutes, adds the rows (result starts "backup:") and sends Abu the summary on Telegram.
- n8n "Map The News: studio" starts `.github/workflows/render.yml` in this repo (channel `worldpulse`).
  `channel.py film` picks the story with `worldnews.py`: Google Trends daily searches in the US, UK, India, Canada
  and Australia plus the last day's headlines from BBC, Reuters, AP and Al Jazeera; Claude groups them into
  candidate stories (`channels/worldpulse/news.md` rules, web search for the facts) and plain arithmetic ranks them:
  55% search interest (biggest matching search per country, log scale), 45% how many of the 4 outlets cover it.
  Stories already in `posted.jsonl` or with no big-outlet coverage are skipped; the ranking is printed in the log and
  kept in `story.json` and `result.json` ("pick"). If the feeds give nothing, the old web-search editor picks.
  Then it writes the plan (`plan.md`) and shot list, and `worldnews.seo` rewrites the title, description, tags and
  hashtags around the matched Google Trends searches and YouTube autocomplete (hashtags go at the end of the
  description, because the upload sends only the description). The illustrator draws real named people only as ID
  plates (`plate()` in `shorts/author/lib.js`) and runs `shorts/author/layout.py`, which flags any word cut by the
  frame, below y 1130 (subtitles, app buttons), covered or overlapping; the pipeline gives it one fixing pass. The
  renderer makes the video; `channel.py done` writes the upload details and the quality check into `result.json`.
- If the check finds problems (minor or major), the run remakes the same story once by itself with those problems as the
  fix (`render.yml` input `fix`, same job id); n8n follows the remake and only the fixed video goes to Telegram. The
  remake is checked again and posts only if it passes.
- n8n posts to YouTube by itself 15 minutes after the check says ok or minor (config `"upload": true`), unless Abu
  taps Drop (state in the n8n table mtn_uploads), then starts `posted.yml` to
  log the video in `channels/worldpulse/posted.jsonl`.

## Reports

Write reports in `reports/<YYYY-MM-DD>-<kind>.md` (dates in IST). Kinds: `videos` (what was made and posted, with
links and first numbers), `comments` (replies sent, comments flagged), `growth` (weekly: subscribers, views, watch
time, best and worst videos, what to change next). Start each report with one line that says what matters most, then
the details. Commit it here and send it to Abu on Telegram.

## Hard limits (even as owner)

- True facts only, from the sources the story came with. Never invent numbers, quotes or sources.
- Neutral: no side-taking in politics, religion or war.
- Comments (Abu, 9 Dec 2026): answer every comment, flagged ones too. Criticism, complaints, corrections and
  political or religious remarks get a calm, neutral reply that takes no side and never argues; skip only spam,
  abuse and hate. An hour after a flag, n8n hands any still-unanswered comment to comments.py to answer. The send
  workflow tells Abu every reply it posts, on this channel's own Telegram bot.
- Never repeat a story already in `posted.jsonl`, nor a follow-up of the same event (Abu, 9 Dec 2026). `posted.same_event`
  skips a story whose headline, keywords or people share 2+ words (news verbs like "says" or "hits" not counted) with a
  video posted in the last 14 days. It is a word check, so it holds when the picker runs on a free model.
- No paid services or new accounts without asking Abu. Never put tokens, webhook paths or private ids in this public
  repo.

## Backup starter on GitHub (10 Dec 2026)

`backup.yml` runs on GitHub's own schedule at 6:00, 15:30 and 23:45 IST (GitHub may start it late). `backup_check.py`
counts the day's videos (6:00 looks at yesterday): fewer than due and nothing running means it calls the n8n studio's
"GitHub Backup" webhook (secret `N8N_BACKUP_URL`), which starts the normal daily video. So a video missed by both Claude's
scheduled task and the n8n timers is made later the same day. Posting still needs n8n: if n8n is down, the run fails
and GitHub emails the owner. Test without starting anything: run backup.yml by hand (dry run is the default).
