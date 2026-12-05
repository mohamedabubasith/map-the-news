<p align="center">
  <a href="https://www.youtube.com/@MapTheNews"><img src="channels/worldpulse/brand/mapthenews-profile-800.png" width="180" alt="Map The News logo" /></a>
</p>

<h1 align="center">Map The News</h1>

<p align="center">
  <a href="https://www.youtube.com/@MapTheNews">youtube.com/@MapTheNews</a><br />
  The world's big story, explained in one minute. English YouTube Shorts, one a day.
</p>

Everything this channel needs lives in this repo: the code that makes each Short, the GitHub Actions that run it, the
channel's data, its Claude skills and the reports.

| Path | What it is |
|---|---|
| [`OWNER.md`](OWNER.md) | Who runs the channel and how. Read it first. |
| [`.github/workflows/render.yml`](.github/workflows/render.yml) | Makes one Short: picks the news story, writes the script, voice, pictures, music, render, quality check. |
| [`.github/workflows/posted.yml`](.github/workflows/posted.yml) | Logs each posted video so a story is never made twice. |
| [`channels/worldpulse/`](channels/worldpulse/) | The channel's data: config, news-editor rules (`news.md`), script rules (`plan.md`), logo, brand files, `posted.jsonl`. The folder keeps the channel's first name, World Pulse. |
| [`channel.py`](channel.py) | Picks today's story and writes the plan and shot list; writes the upload details and quality check. |
| [`shorts/`](shorts/), [`render.py`](render.py), [`qa.py`](qa.py) | The video renderer and the quality check. |
| [`.claude/skills/`](.claude/skills/) | YouTube skills: titles, SEO, Shorts, retention, comments, audits. |
| [`reports/`](reports/) | Reports on what was made and posted, comments and weekly growth. |

The Telegram bot and the YouTube upload run in n8n ("Map The News: studio"); it starts `render.yml` here and posts
after the quality check passes.

Secrets used by the Actions: `CLAUDE_CODE_OAUTH_TOKEN`, `HF_TOKEN`, `GEMINI_API_KEY`.
