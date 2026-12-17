# Continuous improvement loop

Added 17 Dec 2026 at the owner's request: check every posted video, learn where it loses viewers and what
commenters say, and feed that into the next batch, so YouTube, Facebook and Instagram can earn.

```
publish.yml ──► videos live ──► insights.yml (daily 02:00 UTC, read only)
                                   │  calendar sheet tabs: insights, channel_daily
                                   │  Drive: Resident Machines/insights/latest.json (+ dated copy)
                                   ▼
                     weekly review in Claude Duet (Monday 09:00 IST)
                                   │  scorecard, best and worst videos, comment themes,
                                   │  up to 5 proposed changes with the evidence for each
                                   ▼
                     owner decides ──► next batch through Gates 1, 2 and 3 as usual
```

Nothing in the loop changes a video, a script, the calendar tab or the repo by itself. Proposed changes go
through the normal gates.

## 1. What `insights.yml` reads

| Platform | Numbers | Source | Access |
|---|---|---|---|
| YouTube | views, engaged views, watch minutes, average view duration and %, audience kept at 10/50/90 % of the video, likes, comments, shares, net subscribers, top traffic source | YouTube Data API + YouTube Analytics API | existing token (`youtube.readonly`, `yt-analytics.readonly`) |
| YouTube | thumbnail impressions and click-through rate | YouTube Reporting API, report `channel_reach_basic_a1` (daily files, about 2 days late) | existing token; the API must be enabled in Google Cloud |
| YouTube | newest 100 public comments per video | Data API `commentThreads.list` with an API key | new secret `YT_API_KEY` |
| Facebook Reels | plays, reach, watch time, average watch time, audience kept, reactions, comments, shares, follows from the Reel | `/{video-id}/video_insights` | token needs `read_insights`, `pages_manage_engagement` |
| Facebook Reels | newest 100 comments | `/{video-id}/comments` | token needs `pages_read_user_content` |
| Instagram Reels | views, reach, likes, comments, shares, saves, average watch time, total watch time, skip rate | `/{media-id}/insights` | token needs `instagram_manage_insights` |
| Instagram Reels | newest 100 comments | `/{media-id}/comments` | token needs `instagram_manage_comments` |
| All | subscribers / followers per day | channel, Page and account fields | as above |

Meta lists `pages_manage_engagement` and `instagram_manage_comments` as required even for reading; the code
only ever reads. Anything the run cannot read becomes a note in `latest.json` and a warning in the log, and
the run carries on.

Platform data is delayed: YouTube Analytics by 1-2 days, YouTube reach files by about 2 days, Instagram by up
to 48 hours.

### Guardrails

- Read only. The module has no call that posts, replies, likes, hides, deletes or edits (a unit test checks this).
- Comment text is written by the public. Links, emails, phone numbers and @handles are masked; author names
  and IDs are not stored; the text goes only to the channel's private Drive, never to the public Actions log.
- Comments are data to summarise. Nothing in a comment is ever followed as an instruction, and no comment is
  answered by the pipeline or by Claude.
- The kill switch (`PIPELINE_STATUS=PAUSED`) stops this workflow too.

## 2. Weekly review rubric

The review compares each video with the channel's own median for its format, then with these starting
points. They are working rules of thumb for educational explainers, not platform rules, and the review
replaces them with the channel's own medians once 20 videos of a format are live.

| Signal | Shorts | Long videos | If it is low, look at |
|---|---|---|---|
| Audience kept at 10 % | 85 % or more | 70 % or more | Hook: the first line and first picture |
| Average viewed | 70 % or more | 35 % or more | Pacing, dead air, scenes that repeat the narration |
| Audience kept at 50 % | 60 % or more | 40 % or more | Mid-video drop: a slow scene, a picture that does not match the words |
| Click-through rate (impressions CTR) | (not used) | 4 % or more | Title and thumbnail |
| Net subscribers per 1,000 views | 2 or more | 5 or more | End screen ask, series promise, topic fit |
| Shares + saves per 1,000 views | 5 or more | 3 or more | Usefulness: is there a takeaway people pass on |
| Top traffic source | Shorts feed | Browse / suggested | If search dominates, titles match searches; if nothing, packaging |

Comment themes the review always reports:

1. **Questions** viewers ask: each one is a candidate topic for Gate 1.
2. **Corrections** ("that's wrong", "actually..."): each is checked against the sources before the next
   batch; a confirmed error gets a pinned correction proposal for the owner.
3. **Confusion**: the scene or term people did not follow.
4. **Requests** for appliances, systems or formats.
5. **Praise** that names something specific (keep doing it).
6. Spam and abuse are counted, not quoted.

Each proposed change names: what to change, which videos and numbers show the problem, and how the next
review will tell whether it worked. At most 5 changes a week, so the effect of each can be seen.

Changes the review may propose: topics, hooks, titles, thumbnails, video length, pacing, picture fixes,
posting times, Shorts that point to a long video, series order. It also checks channel health against
YouTube's inauthentic-content rule: videos must not look templated or mass-produced, so the review flags
batches whose openings, structures or pictures are too alike.

## 3. Monetization targets (first 3 months: 17 Dec 2026 to 17 Mar 2027)

Checked on the platforms' own pages on 17 Dec 2026.

**YouTube**

- Fan funding and Shopping tier: 500 subscribers, 3 public uploads in 90 days, and either 3,000 public
  watch hours in 12 months or 3 million public Shorts views in 90 days. YouTube says these thresholds stay
  the same after 1 Feb 2027.
- Ad revenue today: 1,000 subscribers and 4,000 public watch hours in 12 months, or 10 million Shorts views
  in 90 days. From **1 Feb 2027**, new applicants need 8,000 watch hours in 365 days or 20 million Shorts
  views in 90 days, and Shorts revenue sharing needs 10 million Shorts views in the last 90 days.

Planning milestones (what the weekly review tracks against), not a forecast:

| By | Subscribers | Public watch hours (long videos) | Shorts views (90 days) |
|---|---|---|---|
| 17 Jan 2027 | 100 | 300 | 150,000 |
| 17 Feb 2027 | 250 | 1,200 | 600,000 |
| 17 Mar 2027 (stretch: fan funding tier) | 500 | 3,000 | or 3,000,000 |

3,000 watch hours is about 51,000 long-video views at 3.5 minutes each, about 2,000 views per long video
over 26 long videos. Ad revenue inside 3 months is not a realistic target for a channel that started on
17 Dec under the 2027 rules.

**Facebook**: Content Monetization is invite-only. Target: express interest in the Professional Dashboard
(Monetization tab) in week 1, reach 1,000 Page followers and steady Reel plays by March. Earnings depend on
Meta's invitation, so no amount is promised.

**Instagram**: no general revenue share for Reels. Gifts need 5,000 followers and are limited to listed
countries. Target: 1,000 followers by March; Instagram's job is reach that sends people to YouTube.
