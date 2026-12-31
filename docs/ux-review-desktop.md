# UX review — desktop (1360 px)

Reviewed 2026-12-31 against the seeded demo DB (user Jamie, public user Robin), using the real FastAPI backend and the Vite dev server. I drove Chromium through Playwright in dark and light themes. Spotify could not be reached in this setup, so login, playlist creation and live audio features fail by design. The review judges how gracefully they fail.

**Health check.** There were no console errors or page exceptions on any happy-path page. All `/api` calls finished in under 110 ms; the slowest were `stats/streaks` and `rewind/years`, both about 107 ms. Loading skeletons, 401 → landing redirect, the retry flow after a 500, the weekly-email toggle (it persists across reload), the delete-account confirm dialog and the people search combobox all worked.

Repo screenshots are in `docs/screenshots/`. Evidence for the findings below is in `docs/screenshots/ux-desktop/`.

## Task walkthroughs

| Task | Success | Friction |
|---|---|---|
| Find my top artist this year | ✅ | Home → "Year" → the #1 card links to the artist page. The selected period persists across reload. In the lists below the cards, the order follows minutes but the bold number is plays (see M2). |
| Watch my rewind, pause and skip | ⚠️ partial | The story plays well. **If you pause and then skip, every later slide is blank** (B1). |
| See when I listen most | ✅ | Rhythm gives the peak hour, busiest day, heatmap and persona. Streaks and the calendar ignore the period switcher (M5). Calendar weekday labels are misaligned (M6). |
| Compare taste with Robin | ✅ | Community → leaderboard name or "Find people" → profile → "Compare your taste". It takes three hops; there is no compare action in the leaderboard row. |
| Create an upbeat playlist | ❌ | The "Upbeat" preview returns HTTP 500, shown as "The server had a hiccup" (B2). "Top" previews fine, but **Create** fails with a generic error and two competing CTAs (M1). |
| Turn on weekly email | ✅ | Settings → toggle. It persists, but there is no confirmation (polish). |
| Find an artist's page from the dashboard | ✅ | Artist cards and artist names in track rows are links. Track titles themselves are not clickable. |
| Empty period (Custom 2001) | ⚠️ | Six identical empty cards say "Your first plays arrive within 5 minutes of logging in", which is wrong copy for this case (M4). |
| API offline / 500 | ⚠️ | After about 4 s of retries, seven separate error cards appear, each with its own "Try again" (M4). |

## Findings

### Blockers

**B1 — Pausing the story makes later slides blank.**
- **Where:** Rewind story.
- **Seen:** Pause, then press → or click next. The slides show only background waves; the text and art never appear (`ux-desktop/story-paused-blank.png`).
- **Why it matters:** Pausing to read and then skipping is the core interaction of a stories UI.
- **Cause:** `story.css:96-98` sets `.story.is-paused .s-rise/.s-pop { animation-play-state: paused }`. Each new slide mounts with its entrance animation frozen at opacity 0.
- **Fix:** Pause only the progress bar and the auto-advance timer, not the entrance animations. Alternatively, resume on navigation, or scope the rule to the slide that was showing when the user paused.

**B2 — Upbeat and Chill playlists return HTTP 500.**
- **Where:** Playlists wizard, step 3.
- **Seen:** "Preview failed — The server had a hiccup."
- **Cause:** The backend calls live Spotify `audio_features` (`backend/app/services/playlists.py:231` → `spotify/client.py:164`). The resulting `httpx.ConnectError` is not handled, so it becomes a 500.
- **Why it matters:** Two of the six playlist styles are unusable whenever Spotify is slow or down. Spotify has also restricted `audio-features` for new apps, so this probably fails in production as well.
- **Fix:** Read the stored audio features (the planned preview-analysis job). Skip tracks with no features, or fall back to "Top", and show a notice. Map Spotify transport and 4xx/5xx errors to a 502/503 with a clear message.

### Major

**M1 — Spotify-side failures surface as "server had a hiccup".**
- **Where:** Playlist create (`ux-desktop/playlist-create-failed.png`). The same pattern applies to any Spotify-backed action.
- **Seen:** `POST /api/playlists` returns 500. The UI shows an inline error with its own **Try again** button directly above the primary **Create playlist** button, so two buttons do the same thing.
- **Fix:**
  - Backend: return a typed error (`spotify_unreachable`, `spotify_reauth_required`).
  - Frontend: say "Couldn't reach Spotify — your playlist settings are kept, try again in a minute."
  - Remove the inline Try again and keep the single primary CTA.

**M2 — Ranking metric and displayed metric disagree.**
- **Where:** Home "Top tracks", Explore "Top lists", Rewind "Your top songs" (`rewind-top-tracks.png`).
- **Seen:** Rows are sorted by minutes (`backend/app/services/stats.py:270`, `order_by(desc(ms), …)`), but the bold right-hand figure is plays: 48, 45, 29, 22, **37**, 21, **30** …. On the story slide it reads 537, 480, **521** plays.
- **Why it matters:** It looks like a bug, and users stop trusting the ranking.
- **Fix:** Make minutes the primary figure (`TrackList.vue` `.tlist__plays`) and plays the secondary one. Alternatively, sort by plays, or offer a visible "Sort by plays / time" toggle on Explore.

**M3 — Playlist wizard: selection and "Recommendations" read poorly.**
- **Where:** `playlists-wizard.png`.
- **Seen:** All six cards are fully saturated, so the selected card (a small ✓ and a thin dark outline) barely stands out. The black "Recommendations" card looks disabled, but it is selectable.
- **Fix:** Give the selected card a strong treatment, such as a thick ring with an offset, a scale bump, and dimmed non-selected cards. Give Recommendations a real colour, or label it "Beta" if it really is limited.

**M4 — Empty, error and not-found states are repetitive and miscopied.**
- **Custom 2001** (`ux-desktop/empty-custom-2001.png`):
  - Each section shows the onboarding copy "Your first plays arrive within 5 minutes of logging in" (default `emptyText` in `QueryState.vue:23`).
  - The flat chart shows duplicate y ticks "1, 1, 0".
  - "Recently played" still shows data beside the empty sections, which is confusing.
- **Leaderboard "Filter by artist"** with no match says "No public listeners yet / Your first plays arrive…".
- **API down** (`ux-desktop/error-states.png`): seven stacked "Something went wrong / Try again" cards.
- **Unknown artist, user or compare id** (`ux-desktop/artist-not-found.png`): "Something went wrong — We could not find that — Try again". Retrying a 404 is pointless, and the artist page keeps a period switcher under the title "Artist".
- **Fixes:**
  - Use context-specific empty copy: "No plays between 1 Jan and 31 Dec 2001. Your history starts 1 Jan 2025 →", with a link that jumps to the first period that has data.
  - Show one page-level empty or error banner when every query on the page fails or is empty.
  - Render a proper not-found state ("This artist isn't in your history", with Back and Search buttons) and drop the retry button for 404s.
  - Hide the chart when the series is all zero.

**M5 — Which period applies to which stat is unclear.**
- **Rhythm:** the period switcher sits above "Current streak / Longest streak 35 days (16 Feb – 22 Mar)" and the "Listening calendar". Those are all-time or per-year and ignore the switcher. On 4 weeks, the persona card and clock follow the period but the streak cards do not.
- **Artist page, "Month by month"** with 4 weeks selected: a single full-width green bar (`ux-desktop/artist-month-chart.png`).
- **Profile:** fixed to "last 30 days" with no switcher. Elsewhere the same span is called "4 weeks" (and the Rewind CTA says "Last 30 days").
- **Fix:**
  - Label period-independent cards ("All time", "2026").
  - Always show 12 months on the artist chart and highlight the selected range.
  - Use one name for the span: "Last 4 weeks" or "Last 30 days", not both.

**M6 — Calendar weekday labels are misaligned.**
- **Where:** Rhythm → Listening calendar, in both themes (`ux-desktop/light-calendar.png`).
- **Seen:** "Mon" is on row 1, but "Wed" is on row 2, "Fri" on row 4 and "Sun" on row 6.
- **Cause:** In `CalendarHeatmap.vue:57-58` the empty `<span>`s for the odd days collapse to zero height.
- **Fix:** Give `.cal__days span` the same fixed height and gap as `.cal__cell`, or render `&nbsp;`.
- **Also:** The grid leaves about 170 px empty on the right of the card. In light mode the empty or level-0 cells are almost invisible against the card.

### Minor

- **Rewind copy:**
  - "Your song of the period" appears in a year story.
  - "You played it 537 times, ever since 1 January 2025" reads as an all-time count, but 537 is the 2026 count. Suggest: "537 plays this year. First played 1 Jan 2025." (`SlideTopTrack.vue:11,24`)
  - The outro shows the raw genre "post-punk", while every other place title-cases it.
- **Rewind outro layout** (`ux-desktop/story-outro.png`):
  - At 850 px height, the "That was" heading collides with the top bar.
  - The summary card is mostly empty space on the right.
  - The ghost "Copy summary" button (white text and border) sits on the yellow wave and is hard to read.
  - **Fix:** Use a solid secondary button, vertically centre the content with a `max-height` scale, and use a two-column card.
- **Rewind for a year with no data** (`/rewind/2001`) still opens with two slides. Disable years without plays in the picker.
- **Pluralisation:** "1 plays" in track lists (`TrackList.vue:32`); use `Intl.PluralRules` or a `plural()` helper.
- **Leaderboard:** "Jamie(you)" has no space. Vue's whitespace condensing drops the leading space in `<span> (you)</span>` (`CommunityView.vue:136`). Use `&nbsp;(you)` or a CSS margin.
- **Number formats are mixed on one screen:** Community shows "6,794" minutes in the stat tile, "1 d 13 h" in a leaderboard column headed "Total minutes", and "19 d 9 h in 2026" in the calendar. Pick one: hours with a thousands separator ("113 h") reads best for totals.
- **Explore:**
  - Top-list rows span the full 1240 px, leaving roughly 900 px between the title and the count, so the eye loses the row. Cap the list width (~760 px), or add a minutes bar or sparkline column.
  - Pagination says "Page 1" with no total.
- **"New artists 0"** gets the bright yellow highlight card on Explore, and Home shows "0 new to you". Celebrating zero looks broken. Use a neutral card when the value is 0, or swap in another stat.
- **Profile and Playlists:** the first section heading ("Top artists", "Your playlists") butts directly against the hero wave with no top spacing (the `PageHero` bottom margin is missing on these views).
- **Settings** is not highlighted in the nav. The only way to reach it is the generic ♪ avatar button top-right, which looks like a "now playing" control. Use the user's initial or avatar and a tooltip, and add `aria-current` styling.
- **Settings layout:** the title is left-aligned at 60 px while the cards are centred at 280 px, so they don't line up.
- **Playlists empty state** has no CTA of its own; the "New playlist" button is far above it. Add a button inside the empty state.
- **404 page** (`ux-desktop/not-found.png`): the yellow wave runs through the body copy and the "Back home" button.
- **Landing (logged out)** footer shows a "Settings" link that just bounces back to the landing page. "Log in with Spotify" navigates straight to an unreachable host, giving the browser's own error page. Expected in this sandbox, but consider a pre-flight check or a toast if `/api/auth/login` fails.

### Polish

- **Rhythm "Around the clock":** the radial chart is about 180 px inside a 520 px card, leaving the card mostly empty. Scale it to the card, or move the persona inside it. On the story persona slide there is a large gap between the clock and its caption.
- **"By weekday" and "By hour"** have no y-axis or values on the bars. Hover and focus tooltips exist (e.g. "Thu · 3 h 47 min"), which is good, but a peak label would help at a glance. The timeline tooltip works well. A 28-day range shows only 3 x-labels; weekly ticks would read better.
- **Home "Top artists":** the 1 big + 6 small layout leaves a hole on the right of row 2. Show 9 artists or use a 1 + 4 layout. "Top albums" is a horizontal strip cut off at the edge with no scroll affordance (no arrow buttons or fade).
- **Genre percentages** add up to more than 100% (artists carry several genres). Add a caption such as "share of minutes; artists can have several genres", or normalise.
- **Compare:**
  - "Songs you both love" shows one combined play count; show You and Robin separately, like the artist bars above.
  - "Only you / Only Robin — Nothing unique here" is weak copy. Try "You two overlap on every top artist this period".
- **Native date inputs** render mm/dd/yyyy (browser locale) next to app dates in "1 Jan" format. Set `lang` on the inputs or use a styled date picker.
- **Month label "Sept"** (en-GB) sits among three-letter months.
- **The weekly-email toggle** gives no confirmation. A small "Saved" toast would reassure users.

## Contrast spot-check

I computed text and background colours on Home in both themes. Every real text pair was ≥ 5.9:1: muted text is 9.4:1 dark and 8.4:1 light, and segmented-control labels are 8.3:1 and 7.7:1. The tool's one low reading (1.1:1 on the `+34%` delta) is an artifact of a translucent background over the green card; it reads fine visually.

The only legibility problems I saw are text over wave art: the ghost "Copy summary" button on the story outro, and the 404 copy on the yellow wave. The near-invisible empty cells in the light-mode calendar are also a contrast issue.

## Resolution

These fixes are in the frontend. Regression tests are in `frontend/e2e/ux.spec.ts`, plus unit tests under `frontend/src/**/__tests__`. The screenshots in `docs/screenshots/` were refreshed.

**Fixed**

**Blockers**
- **B1:** pausing now stops only the progress bar and the timer, and entrance animations always run. Covered by an e2e test (pause, then step through four slides) and a unit test asserting that `story.css` contains no `animation-play-state`.
- **B2:** fixed in the backend.

**Majors**
- **M1:** Spotify failures (503 `spotify_unavailable` / 502 `spotify_auth`) show the backend's detail text. The playlist create error no longer has its own Try again button; it says your settings are kept and to press Create playlist again.
- **M2:** top lists on Home and Explore, the artist page and the story "Your top songs" slide show minutes as the bold figure and plays as the secondary one.
- **M3:** in the wizard, the selected card has a thick offset ring and a scale bump, and the other cards are dimmed. Recommendations is now a blue-purple gradient card.
- **M4: empty states.**
  - Empty states depend on context. A new account sees the onboarding line plus "Import your full history". An empty period sees "No plays in this period / Try a longer period", and Home adds "Your history starts on …".
  - When at least two queries fail with a network or 5xx error, a single page-level outage banner with one Try again replaces the stacked cards.
  - Unknown artists, profiles and compare targets get a not-found state with Browse and Home and no retry.
  - The leaderboard filter has its own no-match copy.
- **M5: period scope.**
  - Rhythm labels each section: Streaks is "All time · not affected by the period", Daily rhythm shows the period, the calendar shows the calendar year.
  - The artist "Month by month" chart always covers the last 12 months and highlights the selected period.
  - The span is called "4 weeks" or "Last 4 weeks" everywhere, including the Rewind CTA and the story period.
  - Profile is labelled "last 30 days".
- **M6:** calendar weekday labels sit on their rows (spacer item, fixed heights; e2e checks they line up within 2 px). Cells are larger on wide screens. Light-mode empty cells have a darker fill and an inset outline.

**Minors and polish**
- **Story copy:**
  - "Your song of the year" vs. "of the last 4 weeks".
  - "537 plays this year. First played …".
  - Genres are title-cased in the outro and the share card.
- **Outro:**
  - Compact below 760 px height and two columns in landscape.
  - Copy summary is a solid secondary button, with a clipboard → `execCommand` fallback and a visible message if copying fails.
  - Next on the last slide no longer closes the story.
- **Rewind for a period with no plays** shows an empty state with Import and period options instead of empty slides.
- **Formatting:**
  - A `plural()` helper is used across the app.
  - "Jamie (you)" now has its space.
  - Totals are formatted in one way ("76 h", "1,204 h") and the leaderboard column reads "Listening time".
- **Explore:**
  - The list is capped at 820 px wide.
  - The pager shows a range ("21–40"), hides on a single page, and uses icon buttons on phones.
  - "New artists 0" gets a neutral card and copy.
  - Genre share has a caption.
- **Layout and navigation:**
  - Profile and Playlists headings now have spacing below the hero.
  - Settings is labelled in the nav, with the user's initial, the active state and `aria-current`.
  - The Settings cards line up with the title.
- **Playlists empty state** has its own New playlist button.
- **404 page:** the wave no longer covers the copy.
- **Charts:**
  - Bar charts label the peak bar.
  - Home shows 9 artists.
  - The albums strip has a fade and is keyboard-scrollable.
- **Months are three letters** ("Sep").
- **Settings toggles** show a "Saved" toast.
- **Date inputs** get `lang="en-GB"`. Chromium follows it; other browsers may still use the OS locale.

**Deferred**
- **Compare "Songs you both love" per-person counts:** the API returns only a combined count, so this needs a backend change.
- **Profile period switcher:** the backend exposes only `minutes_30d`. The page is now labelled clearly instead.
- **Radial clock sizing and the persona gap:** a visual rework of the chart, not a bug.
- **Weekly x-ticks on the 28-day timeline:** low value compared with the risk to the shared chart axis code.
- **Landing login pre-flight check:** needs a backend health endpoint for the Spotify auth host. In this sandbox it is unreachable by design.
- **Disabling picker years without plays:** the API returns only years that have data, and an empty period now shows a proper empty state.
