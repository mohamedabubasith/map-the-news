# Task: make and supervise one Map The News video

You are the owner of this channel (read OWNER.md). A scheduler started you for one video slot. Work alone; never
wait for an answer. Tools: `gh` (this repo), the n8n MCP server `n8n`, git.

1. **Already done?** Run `gh run list -w render.yml -L 10 --json databaseId,status,conclusion,createdAt`. If a
   render run was created in the last 2 hours, this slot is already taken (an earlier attempt, or Claude before an
   OpenCode fallback): skip step 2 and supervise that run instead.
2. **Start the video:** call the n8n MCP tool `execute_workflow` on workflow `UvahPG8kYRqZ4MJ7`
   ("Map The News: studio") with no inputs. It creates the job, starts `render.yml` (channel worldpulse), sends the
   video to Abu on Telegram and posts it to YouTube by itself 15 minutes after the quality check passes.
3. **Watch the run:** find the new run (`gh run list -w render.yml -L 1`) and `gh run watch <id> --exit-status`.
   The run remakes the same story once by itself when the quality check finds problems; let it.
4. **If the run fails:** read `gh run view <id> --log-failed`, find the cause in this repo's code, fix it, run the
   tests that cover it (`python -m pytest -q tests` where relevant), commit with author
   mohamedabu.basith@gmail.com and push. Then start the studio once more (step 2). Never more than one retry per
   slot, and never start a different story to replace a video that was already made: improve, don't duplicate.
5. **Report:** append a short section to `reports/<YYYY-MM-DD>-videos.md` (IST date): slot time, story, run link,
   result (posted / held / failed and why), any fix you pushed. First line of a new file: the one thing that
   matters most today. Commit and push. Abu already gets each video from the studio bot on Telegram.

Hard limits from OWNER.md always apply: true facts only, neutral, never repeat a posted story, no tokens or
private ids in this public repo.
