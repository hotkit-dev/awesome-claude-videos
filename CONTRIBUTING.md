# Contributing

Thanks for helping. The list grows from people pointing at good work, so every suggestion counts.

The quickest way: [open an issue](../../issues/new?template=suggest-a-video.yml) with the link to the post. We'll check it and add it.

If you'd rather open a pull request yourself, read on.

## What gets in

A video is added only if all of these are true:

1. **Made with Claude.** The creator says in the post, or in their own reply under it, which Claude model or tool they used (Opus, Fable, Sonnet, Haiku, Claude Code, the Claude app). Videos made with another model, or where Claude was only one of several models doing the same job, are left out. Using other tools alongside Claude (Blender, Tripo, Runway, Midjourney) is fine; say which in `tools`.
2. **A video post.** The post has the video attached natively. Articles, threads without a video, and re-uploads of someone else's video don't count.
3. **Recent.** Posted within the last 90 days when you submit it.
4. **Sourced.** You link the creator's own post, not a repost, an aggregator or a news story about it.
5. **Some traction.** At least 5,000 views on the post when you submit it. We make exceptions for a video that shows something new.

We don't include videos built around someone else's characters or brand in a way that would embarrass the creator if it were highlighted. When in doubt, ask in the issue.

## How to add an entry

1. Add one object to the `videos` array in [`data/videos.json`](data/videos.json). Order doesn't matter; the README sorts by views.
2. Run `python3 scripts/build_readme.py`. It checks your entry and regenerates `README.md` and `prompts/`. Don't edit those by hand; CI fails if they don't match the JSON.
3. Open a pull request with the post link in the description.

```json
{
  "id": "handle-123456",
  "title": "A rocket engine you can take apart in the browser",
  "category": "explainers",
  "model": "opus-5.5",
  "creator": { "handle": "handle", "name": "Display Name" },
  "post_url": "https://x.com/handle/status/1234567890123456789",
  "posted_at": "2026-09-27",
  "duration_s": 35,
  "tools": ["Three.js"],
  "stats": {
    "views": 1184566, "likes": 8377, "bookmarks": 5144,
    "source": "X public counts",
    "read_at": "2026-11-10T12:54+0800"
  },
  "prompt": {
    "status": "shared",
    "kind": "brief",
    "text": "the prompt, copied exactly",
    "source": "post",
    "source_url": "https://x.com/handle/status/1234567890123456789"
  },
  "hotkit": {},
  "verified_at": "2026-11-10"
}
```

Field notes:

| Field | Rule |
|---|---|
| `id` | Creator handle in lowercase, a dash, and the last 6 digits of the post ID. |
| `title` | Your own short description of what the video shows. Don't copy the post text. |
| `category` | One of the `slug` values in `categories` at the top of the JSON. |
| `model` | One of the keys in `models`. Need a Claude model that isn't there yet? Add it in the same PR. |
| `posted_at` | Date of the post in UTC. |
| `stats` | Numbers as shown on the post, plus where and when you read them. If you can't see a number, use `null`; it shows as "—". Never estimate. |
| `prompt.status` | `shared` if the creator published the prompt in the post or in their own reply; `elsewhere` if they put it in a thread, article or repo you didn't copy; `not_shared` otherwise. |
| `prompt.text` | Only for `shared`. Copy it exactly, typos included. Never rewrite, translate, shorten or reconstruct a prompt. A prompt from a third-party site doesn't count unless you can find the creator's own post with it. |
| `prompt.kind` | `full` if the creator labelled it as their prompt; `brief` if the post describes the request in a sentence ("I asked Claude to ..."). |
| `hotkit` | Leave empty. The maintainers fill in remake and skill links. |
| `verified_at` | The day you opened the post and checked all of the above. |

## Removal requests

If you made a video on this list and want it changed or removed:

- Open an issue with the [removal request template](../../issues/new?template=removal-request.yml), or email hello@hotkit.dev from an address we can tie to the account. A DM to the account that posted it works too.
- We don't ask why. We remove the entry, and its prompt file if there is one, within 72 hours and reply when it's done.
- If you only want the prompt taken out, or a credit or link changed, say so and we'll do just that.
- Removed entries are not re-added unless the creator asks.

## Code of conduct

Be kind, credit people, and assume good intent.
