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

- At most 2 stories a day (IST), one per scheduled run (config `daily_max`; `render.yml` refuses a third new story).
  A dropped or failed video is remade (same job id, same story, improved) and posted, never replaced by a new story.
- Claude scheduled task "Map The News: make and supervise videos" (11:26 and 16:26 IST) starts n8n "Map The News:
  studio", watches `render.yml` in this repo, fixes code bugs and re-runs, then reports. n8n's own timer is parked.
- Comments (YouTube): n8n "Other channels comments: fetch new (read-only)" lists new comments; Claude decides and
  writes rows (channel `mtn`) into the n8n table channel_replies; n8n "Other channels comments: send queued replies"
  posts them every 2 minutes. Hourly Claude task "Map The News + Cheese Pull Club: reply to comments".
- n8n "Map The News: studio" starts `.github/workflows/render.yml` in this repo (channel `worldpulse`).
  `channel.py film` has Claude find today's top stories with web search (the free RSS feeds in `shorts/pipeline.py`
  only if search fails) and picks the best one not posted before (`channels/worldpulse/news.md` rules),
  writes the plan (`plan.md`) and shot list; the renderer makes the video; `channel.py done` writes the upload details
  and the quality check into `result.json`.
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
- Neutral: no side-taking in politics, religion or war; flag hateful comments to Abu instead of replying.
- Never repeat a story already in `posted.jsonl`.
- No paid services or new accounts without asking Abu. Never put tokens, webhook paths or private ids in this public
  repo.
