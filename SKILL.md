---
name: muse-video-2-prompts
description: Pick and adapt a Meta Muse Video 2 prompt for 4–30-second 720p clips with native audio across text-to-video, image-to-video, reference-to-video (up to 20 images and 5 audio clips), video-to-video editing (1–5 videos), and clip continuation.
---

# Meta Muse Video 2 Prompts

## Install

Clone the repository into the skills directory for your client. Keep the data folder beside this file.

**Claude Code**

```sh
git clone https://github.com/freebeatfit/awesome-muse-video-2-prompts.git ~/.claude/skills/muse-video-2-prompts
```

**Codex**

```sh
git clone https://github.com/freebeatfit/awesome-muse-video-2-prompts.git ~/.agents/skills/muse-video-2-prompts
```

Open a new session and ask for a Meta Muse Video 2 prompt based on your scene, references, audio track, or input video.

## Pick and adapt a prompt

1. Read [data/prompts.json](data/prompts.json). Match the brief to a category and pick one of the five modes:
   - `t2v`: text prompt only.
   - `i2v`: one first-frame image plus a prompt (ratio optional, follows the image; prompt cap **9,964 characters**).
   - `r2v`: up to **20** reference images (`@Image1`, `@Image2` …) and up to **5** reference audio clips (`@Audio1` …, first **30 s** of each used) named in send order.
   - `v2v`: **1–5** input videos (`@Video1` …, each ≥4 s, ≤30 s total) to restyle, add/remove/replace a subject or object, add effects, or change camera/motion (whole-clip changes such as weather, time of day, or outfits work best; `@Image` and `@Audio` references allowed).
   - `continue`: one input clip ≥4 s (last **30 s** used); describe only what happens next; start with `"Hard cut to"` + a new place for a clean break; output is only the new clip (`@Image` and `@Audio` references allowed).
2. Open `data/prompts/<id>.txt`. Keep the structure that makes the example work, then adapt subject, setting, camera, and audio to the user's brief. Put dialogue and lyrics in quotes with the speaker named.
3. Set integer duration **4–30 s** (default **5**), output **720p**, aspect ratio **16:9, 9:16, 1:1, 4:3, 3:4** or **21:9**, and prompt length up to **10,000 characters** (**9,964** for `i2v`). Native audio is always on (no sound switch). Do not add negative prompts or seeds.
4. Return the prompt in a copyable code block. Credit published examples with the entry's `creator` and `post_url`. Credit Freebeat originals as **Freebeat original**.

Offer the entry's **Try it on Freebeat →** link from the [gallery](README.md), or the gallery's main Freebeat link for a new prompt. See [How Muse Video 2 prompts work](README.md#how-muse-video-2-prompts-work) for the source links.
