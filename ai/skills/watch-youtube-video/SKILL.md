---
name: watch-youtube-video
description: "Watch a YouTube video the way a person does, reading its transcript and its frames, so slides, charts, code and on-screen names are understood in context. Use when the user hands over a YouTube link to study, summarise or quote (a talk, a live stream, a podcast with screen share), or asks for screenshots or \"prints\" of a video."
context: fork
agent: general-purpose
background: false
---

# Watch a YouTube video

The transcript says what the speaker said. The frames show what the audience saw: slide titles, chart values, code, names, URLs. Auto-captions garble proper nouns, and speakers skip half of what their slides show. To understand the video, **watch** it: read the whole transcript, map the slides, then read every frame you will cite at full resolution.

You run in a forked subagent: the frames you read stay out of the caller's context. Your arguments carry the URL and what the caller wants (a summary, quotes, frames to keep and where). Everything you learn reaches the caller only through your final message (see Output).

## Workdir

Frames and media go in a fresh OS temp directory, which the operating system discards on its own: `/tmp` on Linux is cleared at boot or by `systemd-tmpfiles`, `/tmp` in WSL at distro restart, and `$TMPDIR` on macOS after days of disuse. Create it once and reuse it for every step:

```bash
W=$(mktemp -d -t watch-yt-XXXXXX)
```

Keep media and frames in `$W` only, never in the repository or a session scratchpad. When the user wants images kept in a deliverable, copy exactly the frames the deliverable cites out of `$W`, under names like `HHMMSS-topic.jpg`.

## Tools

Look each tool up before falling back:

- `uvx` runs `youtube-transcript-api` and `yt-dlp` without installing them. On this machine it may be off the Bash `PATH`, at `/home/linuxbrew/.linuxbrew/bin/uvx`.
- `ffmpeg`: when `command -v ffmpeg` finds nothing, use the static binary that `imageio-ffmpeg` ships:

  ```bash
  FF=$(uvx --with imageio-ffmpeg python -I -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")
  ```

## Steps

### 1. Metadata

```bash
uvx yt-dlp --skip-download --write-info-json -o "$W/v" "<url>"
```

From `$W/v.info.json`, read `title`, `channel`, `upload_date`, `duration`, `chapters`, and the whole `description`, which often links the slides, repos and the speaker's profiles. Note whether the channel is the event's own or a re-upload, and say so when you cite the video.

When the video is blocked and the JSON is missing, add `--ignore-no-formats-error --extractor-args "youtube:player_client=web_embedded"`. The command warns `Requested format is not available`, but still writes the title, the chapters and the description.

List the speaker's other recordings, such as earlier talks, live streams and interviews, which often hold what this one only mentions:

```bash
uvx yt-dlp --flat-playlist --print '%(title)s | %(url)s' "ytsearch10:<speaker> <topic>"
```

Watch the ones the user's question needs, with these same steps. Reach for wider web research only after these primary sources run thin.

**Done when** you can state who speaks, when, where it was published, its chapter list, and which related recordings exist.

### 2. Transcript

```bash
uvx --from youtube-transcript-api youtube_transcript_api <video-id> --languages <lang> en --format json > "$W/t.json"
```

`<lang>` is the primary subtag of the info JSON's `language` field: `en` for `en-US`, `pt` for `pt-BR`.

Group the segments into lines of about 30 seconds, each prefixed `[mm:ss]`, write them to `$W/transcript.txt`, and read the file end to end before looking at any frame. Fallbacks, in order:

1. For a 429 or an empty result, try `uvx yt-dlp --write-auto-subs --sub-langs <lang> --skip-download -o "$W/subs" "<url>"`, with the same `<lang>`. A 429 is per IP and clears after some minutes.
2. When every source is blocked, ask the user to paste the transcript.

**Done when** you have read every line, and listed the proper nouns the captions may have garbled.

### 3. Video

Run the download in the foreground with a long timeout (up to 600000 ms), so you need no background watcher.

```bash
uvx yt-dlp -f 'bv*[height<=720][ext=mp4]/b[height<=720]' -o "$W/talk.%(ext)s" "<url>"
```

720p keeps slide text legible at a small size. A warning that no JavaScript runtime was found is harmless when the download completes. If the download is blocked, open the video in a browser through the Chrome DevTools MCP and take screenshots at the chapter times. In WSL that MCP runs through `cmd.exe /c npx`.

### 4. Slide map

Build timestamped contact sheets: one frame every 10 seconds, 16 to a sheet.

```bash
"$FF" -loglevel error -i "$W/talk.mp4" -vf "fps=1/10,scale=400:-1,drawtext=text='%{pts\:hms}':x=5:y=5:fontcolor=yellow:fontsize=18:box=1:boxcolor=black,tile=4x4" "$W/sheet_%02d.jpg"
```

Read every sheet. Write a **slide map**: the timestamp where each distinct slide or screen appears, with its title, placed in the transcript's chapters. Sheets locate slides; they are too small to read values from.

**Done when** every chapter has its slides mapped, and you have marked the ones that carry the talk's claims: numbers, diagrams, code, quotes, names.

### 5. Key frames

Extract each marked slide at full resolution:

```bash
"$FF" -loglevel error -y -ss 00:12:35 -i "$W/talk.mp4" -frames:v 1 -q:v 3 "$W/001235-topic.jpg"
```

Read each one. A frame caught mid-transition, with two slides blended, is re-extracted 3 to 5 seconds later.

**Done when** every marked slide has a clean, full-resolution frame that you have read.

### 6. Reconcile

Read the transcript and the frames against each other:

- Take names, numbers, versions and URLs from the full-resolution frame. Spell a name as the slide or the description does, not as the caption heard it.
- Report what a slide shows that the speaker leaves out, such as regressions in a chart the speech calls a win.
- Leave out any value you could not read at full resolution, rather than estimating it.

## Output

Your final message is the whole deliverable, because the caller sees nothing else. It carries the timeline, the glossary, the methodology line, and the absolute path of every frame you cite or kept, so the caller can quote and copy frames without reading the images itself.

- A timeline by chapter. Each point carries its `[mm:ss]`, the speaker's words quoted verbatim in the video's language, and what the slide adds.
- A glossary of the talk's own terms.
- A methodology line: where the transcript came from (auto or manual captions), and how frames were taken (`yt-dlp` and `ffmpeg`, or browser screenshots).

**Done when** every claim carries a timestamp, and every number and name traces to a transcript line or to a full-resolution frame you read.
