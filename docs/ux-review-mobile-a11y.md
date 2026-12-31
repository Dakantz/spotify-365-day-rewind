# UX review: mobile, story player and accessibility

Reviewed 2026-12-31 against the Vite dev server (`:5173`) and the real backend with the seeded demo DB (user Jamie).
Tools: Playwright/Chromium with iPhone 13 emulation, a 360×740 touch viewport, 360×640, iPhone 13 landscape and 1280×800 desktop. axe-core 4.x was injected on every view in dark and light themes, with `reducedMotion: 'reduce'` so that count-ups settle before measuring. Scripts are in `/tmp/claude-0/s/556308175165/scratchpad/ux-mobile/` (scratch, not committed).

## Summary

The basics are in good shape:
- No view has horizontal overflow at 360 or 390 px.
- Every page has exactly one `h1`, plus header/nav/main/footer landmarks.
- The skip link works.
- Focus rings are visible everywhere (3 px outline).
- Settings dialogs use native `<dialog>`, so focus restores on Esc.
- Segmented controls are proper arrow-key radio groups.
- There are no console errors.
- "Now playing" hides itself quietly when Spotify is unreachable.

Story player: tap zones, hold-to-pause, keyboard control and per-slide timings work, and Save as image works. Slide timings measured 5.0 s for the intro and 7.0 s for minutes, which matches `slideTheme.ts`.

The main problems are in the story player on real phone sizes:
1. The outro/share slide is clipped, and its buttons sit under the nav buttons.
2. Swipe gestures are cancelled whenever they start on slide content.
3. The peak-day track chip has a broken layout.
4. Big numbers are hidden from screen readers (`CountUp`).

On mobile, nothing above the fold opens the Rewind: the only entry point is about 5,500 px down the dashboard.

## axe results (violations: nodes by impact)

Dark and light results were identical apart from Settings. The 360 px viewport matched iPhone 13.

| View | Dark | Light | Rules |
|---|---|---|---|
| Landing (logged out) | 0 | 0 | — |
| `/` Dashboard | serious 6 | serious 6 | `aria-prohibited-attr` ×5 (CountUp), `scrollable-region-focusable` ×1 (`.albums`) |
| `/rhythm` | serious 33, minor 21 | same | `aria-prohibited-attr` ×33 (CountUp + BarChart columns), `empty-table-header` ×21 (HourHeatmap) |
| `/explore` | serious 3 | same | `aria-prohibited-attr` (CountUp) |
| `/artist/:id` | serious 4 | same | `aria-prohibited-attr` (CountUp, `.bars__col`) |
| `/community` | serious 3 | same | `aria-prohibited-attr` (CountUp) |
| `/u/:id` | 0 | 0 | — |
| `/compare/:id` | 0 | 0 | — |
| `/playlists` (+ wizard) | 0 | 0 | — |
| `/settings` | serious 1 | 0 | `color-contrast`: Delete account 2.81:1 |
| `/about`, 404 | 0 | 0 | — |
| `/rewind`, every slide | serious 1 on minutes, top_artist, top_track, peak_day, streak, on_repeat | — | `aria-prohibited-attr` (CountUp) |
| `/rewind/recent` | same as `/rewind` | — | — |

axe does not check text or icons drawn over the SVG waves. Those contrast problems were measured by hand (see M6).

## Touch targets under 44 px (iPhone 13 and 360 px)

| Element | Size | Where | Component |
|---|---|---|---|
| Hourly bar columns (`div.bars__col`, focusable) | **11×179** ×24 | Rhythm, "By hour" | `charts/BarChart.vue` |
| Secondary artist links (`a.tlist__artist`, `a.recent__artist`) | ~90×**26** | Dashboard, Explore, Community, Profile, Compare (4–14 per page) | `stats/TrackList.vue`, `stats/RecentList.vue` |
| Toggle switch button | 68×**40** | Settings ×3 (its `<label>` is clickable, so this is soft) | `ui/ToggleSwitch.vue` |
| Calendar day cells (not interactive; values only in `title`) | 14×14 | Rhythm | `charts/CalendarHeatmap.vue` |
| Weekday bar columns | 44×149 | Rhythm | passes |

Everything else (bottom tabs 60 px, buttons 52/60 px, story controls 44 px or more) passes.

Text under 13 px: Radial clock labels are 9 px (`charts/RadialClock.vue:110`). The explicit badge "E" is 12 px (`stats/TrackList.vue`).

---

## Findings

### Blocker

**B1. Outro/share slide is clipped and its buttons are covered (every phone size, landscape, and desktop at 800 px tall)**
- Where: `/rewind`, last slide.
- What: The kicker "That was" and the title slide up under the story header. "Copy summary" sits under the Prev/Next buttons and under the Paused pill. At 360×640 the overlap was detected programmatically. In iPhone landscape the card overflows top and bottom, and neither action button is visible at all. The other long slides (top artists/tracks) are also clipped in landscape. None of it can be scrolled.
- Why: The share card is the payoff of the story, and on a phone the user cannot reliably reach "Copy summary".
- Fix:
  - `StoryPlayer.vue`: set `.story { grid-template-rows: auto minmax(0, 1fr) }`. Give `.story__stage` a bottom padding equal to the nav height plus `env(safe-area-inset-bottom)`, or better, move Prev/Next/Paused into a real bottom row of the grid so they never overlay content.
  - `story.css`: set `.s-wrap { align-content: safe center }` so overflow falls downward and becomes scrollable instead of disappearing upward.
  - `SlideOutro.vue`: compact the outro at `max-height: 760px` (drop the kicker and shrink the title) and use a 2-column `dl` in landscape.
- Screenshots: `screenshots/ux-review/rewind-outro-overlap.png`

### Major

**M1. Swipe-down-to-close and horizontal swipes fail when started on slide content**
- Where: `StoryPlayer.vue`, pointer handlers.
- What: A swipe that starts over `.story__stage` fires `pointercancel`, never `pointerup`, so the gesture is dropped. The stage is a scroll container (`overflow-y: auto`), and Chromium does not carry the parent's `touch-action: none` across a scroller. Swipes only work when they start on the header strip. Logged sequence: `pointerdown → touchstart → pointercancel → touchend`.
- Why: "Swipe down to close" is the primary mobile exit and it is advertised.
- Fix: Add `touch-action: none` to `.story__stage` (and its children). Once B1 is fixed and slides fit, also drop `overflow-y: auto`. If a slide must scroll, use `touch-action: pan-y` there and accept swipe-left/right only, or handle `pointercancel` by evaluating the swipe from the last `pointermove`.

**M2. Peak-day "most played that day" chip is broken**
- Where: `story/slides/SlidePeakDay.vue`.
- What: The artwork lands in the `2.2ch` rank column and the text in the 64 px column, so the text shows as "rk… / most…" behind the art. The global `.story .s-row` rule (3 columns) beats the scoped `.peak-track` rule: same specificity, later in source order.
- Fix: Write the selector as `.story .peak-track { grid-template-columns: 64px minmax(0, 1fr) }`, or add a `s-row--norank` modifier in `story.css`.
- Screenshots: `screenshots/ux-review/rewind-peak-day-chip.png`

**M3. Animated numbers are hidden from screen readers**
- Where: `ui/CountUp.vue`. Used for every key figure and every big story number.
- What: The visible digits are `aria-hidden` and the value is in `aria-label` on a plain `<span>`. ARIA prohibits naming a generic element, and VoiceOver and NVDA generally ignore it. Story slides then read as "You spent … minutes listening". This accounts for 49 of the axe nodes above.
- Fix: `<span class="count"><span class="visually-hidden">{{ final }}</span><span aria-hidden="true">{{ text }}</span></span>`, and remove the `aria-label`.

**M4. No Rewind entry point above the fold on mobile**
- Where: `layout/TopBar.vue` hides `.topbar__rewind` below 900 px. `RewindCta` is the last section of `DashboardView.vue`, about 5,500 px down.
- Why: The flagship feature can't be found on the device it was designed for.
- Fix: Keep an icon-only Rewind button in the mobile top bar (44 px, label "Play your Rewind"). Also add a compact story "ring" or card right under the hero on the dashboard, Instagram-style.
- Screenshots: `screenshots/mobile-dashboard.png`

**M5. Focus is lost when the story closes**
- What: Open the story from the header Rewind link, then press Esc or Close. `router.back()` runs and focus lands on `<body>`, so a keyboard user restarts from the top of the page.
- Fix: Before navigating, record the opener's selector or ref in a small store (or in `history.state`). After close, focus the opener. Fall back to `#main`.

**M6. Low-contrast story controls over the waves**
- What:
  - The outro "Copy summary" ghost button has white text over yellow/green/coral waves: 1.3–2.9:1.
  - The Prev/Next ghost buttons use `currentColor` over the strongest wave colour. Intro: ink on `#06622a`, 2.5:1. Persona: `#f4eeff` on `#c9a7ff`, about 1.9:1.
  - The "Paused" pill is a translucent scrim on yellow.
- Why: Fails WCAG 1.4.3 (text) and 1.4.11 (non-text).
- Fix: Give `.story__btn` and `.story__paused` a solid backdrop, e.g. `background: color-mix(in srgb, var(--slide-bg) 85%, transparent)` with `backdrop-filter`. Make `.actions__ghost` in `SlideOutro.vue` a solid secondary button, e.g. ink on `#f1f7f2`, which is the same as the card.
- Screenshots: `screenshots/mobile-rewind-1.png` (nav on waves), `ux-review/rewind-outro-overlap.png`

**M7. Delete account button fails contrast in dark theme**
- What: White on `#ff6b4f` is 2.81:1.
- Fix: Use `--on-danger: #1a0602` in dark (6.7:1), or darken `--danger` for button fills. Applies to `variant="danger"` in `ui/BaseButton.vue` and the `tokens.css` dark block.

**M8. Playlist wizard drops focus on every step change**
- Where: `playlists/PlaylistWizard.vue`.
- What: Continue, Back and Preview each remove the button that was clicked, so focus falls to `<body>`. On a phone the viewport also stays where the button was, mid-form, so the new step's heading is off screen. Nothing announces the step change.
- Fix: `watch(step)` → `nextTick` → focus the step's `h3` (give it `tabindex="-1"`) and `scrollIntoView({ block: 'start' })`, offset by the sticky top bar's 65 px (`scroll-margin-top`).

**M9. Listening calendar weekday labels are wrong, and the view opens on January**
- Where: `charts/CalendarHeatmap.vue`.
- What: `span:first-child { grid-row-start: 2 }` takes the first label out of auto-placement, so the following labels fill from row 1. The result: "Mon" is correct, but "Wed" sits on Tuesday, "Fri" on Thursday and "Sun" on Saturday. On mobile the scroller also starts at January, so today (31 Dec) is about 700 px to the right.
- Fix: Render an empty spacer `<span>` as the first grid item instead of using `grid-row-start`. On mount, set `scrollLeft = scrollWidth` when showing the current year.
- Screenshots: `screenshots/ux-review/rhythm-calendar.png`

### Minor

- **Rhythm charts and keyboard/screen readers:**
  - `BarChart.vue` makes every column a focusable `div` with `aria-label` and no role. That is 31 tab stops on Rhythm, and an axe violation. Use one tab stop with a roving index and arrow keys, `role="img"` per bar (or a list), and on touch select the nearest bar while the finger moves across the chart, since the bars are 11 px wide.
  - `HourHeatmap.vue` declares `role="grid"`, but its cells have `tabindex="-1"` and there is no arrow-key handling, so it is not operable. 21 column headers are empty. The 560 px scroller cannot be focused. Use a plain table with visually-hidden hour headers for every column, and give `.heat__scroll` `tabindex="0"` and a label.
  - `CalendarHeatmap.vue` exposes 365 list items, and per-day values exist only in `title`, so touch users can't see them. Add a summary or month table, and tap-to-show values.
- **Album scroller is not keyboard-reachable.** `.albums` in `stats/AlbumGrid.vue` holds no focusable content. Add `tabindex="0"` plus `aria-label`, or make the tiles links.
- **Secondary artist links are 26 px tall.** This passes WCAG 2.5.8 AA but misses the 44 px target. Extend the hit area with padding or `::after { inset: -9px 0 }` (`TrackList.vue`, `RecentList.vue`).
- **Story keyboard edge cases:**
  - Arrow keys pressed while the period `<select>` has focus also change the slide (`onKey` ignores `select` only for Space).
  - Tab leaves the `aria-modal` dialog: after "Next slide" focus goes to `body`.
  - Fixes: skip arrow keys when `e.target` is a `select`; trap Tab inside `.story`, or drop `aria-modal` since the story is its own route.
- **Story announcements are noisy.** `aria-live="polite"` on the whole stage re-reads each full slide every 5–9 s while the story auto-advances. Fixes:
  - Announce only "Slide n of m: <heading>".
  - Mark each slide `role="group" aria-roledescription="slide"`.
  - Pause auto-advance once keyboard focus moves inside the player (or when it was opened by keyboard).
- **"Copy summary" can fail silently.** Self-hosting over `http://<lan-ip>` is not a secure context, so `navigator.clipboard` is undefined. The `catch` swallows the error with no feedback. Add a `textarea` + `execCommand('copy')` fallback, use `navigator.share` on mobile when it exists, and show a toast on failure (`SlideOutro.vue`).
- **Next on the last slide closes the story.** Tap-right or ArrowRight on the outro immediately leaves, which makes it easy to exit by accident while reading or aiming for the buttons. On the last slide, make `next()` a no-op and require Close or swipe (`useStoryPlayer.ts`).
- **Story document title reads "Rewind · Rewind".** Set it from `rewind.title` (e.g. "Your 2026 rewind · Rewind").
- **Settings is hard to find on mobile.** It is reachable only through the avatar, which shows as a grey music-note placeholder when there is no image. Use an initial letter or a gear icon, and consider a 6th tab or a "Me" tab.
- **Spotify outage message is vague.** Creating a playlist while Spotify is unreachable shows "The server had a hiccup". Map the upstream 502/503 to "Couldn't reach Spotify — try again in a minute."
- **Delete dialog focuses the wrong control first.** It focuses the Close button instead of the confirmation input. Put `autofocus` on the input.

### Polish

- The "Last 30 days" story header says "Your rewind". Call it "Your last 30 days". The intro slide repeats the header title verbatim.
- Switching year swaps in the full-screen "Rewinding the tape…" state until data arrives. Use `placeholderData: keepPreviousData` in `RewindView.vue`, or a slim progress indicator.
- The "Around the clock" card leaves about 170 px of empty space under the dial on mobile.
- `<meta name="theme-color">` stays dark in light theme. The sticky top bar has no `safe-area-inset-top` (standalone/PWA) and nothing handles left/right insets in landscape, even though `viewport-fit=cover` is set.
- Explore pagination (Previous / Page 1 / Next) wraps onto two lines at 390 px. Put it on one row with icon-only Prev/Next.
- Reduced motion is honoured: no animations run and count-ups jump straight to the final value. Auto-advance still runs, though; consider longer durations, or start paused, under `prefers-reduced-motion`.

## Verified working

- Skip link focuses `#main`.
- Tab order follows visual order.
- Segmented controls behave as radio groups with arrow keys.
- The timeline chart shows a tooltip from the keyboard.
- The settings dialog restores focus on Esc.
- Toggles are labelled.
- Story:
  - Opening it focuses the dialog.
  - Arrow keys, Space (with a "Paused" status) and Esc all work.
  - Tap zones split 35/65.
  - Hold for 220 ms or longer freezes progress, with no skip on release.
  - The year select updates the URL and restarts at slide 1.
  - The `/rewind/recent` story has all 12 slides.
  - Save as image downloads `rewind-your-2025-rewind.png`.
- "Now playing" quietly hides when Spotify is unreachable.

## Screenshots

`docs/screenshots/`: `mobile-dashboard.png`, `mobile-rewind-1.png` (minutes), `mobile-rewind-2.png` (top artists), `mobile-rhythm.png`, `mobile-playlists.png` (wizard step 1), `mobile-settings.png`.
Evidence: `docs/screenshots/ux-review/rewind-outro-overlap.png`, `rewind-peak-day-chip.png`, `rhythm-calendar.png`.
All taken with iPhone 13 emulation at DPR 2, dark theme.

## Resolution

These fixes are in the frontend. Regression tests are in `frontend/e2e/ux.spec.ts` and `frontend/e2e/mobile.spec.ts`, plus unit tests. All `mobile-*` screenshots were refreshed (iPhone 13).

**Fixed**

**Blocker**
- **B1: the story is a three-row grid** (`auto minmax(0,1fr) auto`): header, stage, and a footer holding Paused, Prev and Next. Controls can no longer cover content.
  - Slides scale to fit the stage (`--fit` set by a ResizeObserver) and use `align-content: safe center`.
  - Text and art sizes depend on the viewport height.
  - The outro is compact below 760 px height and uses two columns in landscape.
  - An e2e test walks every slide at 390×664 and 844×390 and checks that the content never overlaps the header or footer, and that Copy summary is fully in view.

**Majors**
- **M1: swipes.** The stage has `touch-action: none` and `overflow: hidden`. `pointercancel` evaluates the swipe from the last `pointermove`. A CDP touch e2e test starts the swipe on slide text.
- **M2:** the peak-day chip uses a `s-row--norank` modifier.
- **M3:** CountUp now uses visually hidden text with the final value and no `aria-label`. Unit tested.
- **M4: Rewind on mobile.**
  - The mobile top bar has an icon-only Rewind button ("Play your Rewind", 44 px).
  - Home has a "Play your 2026 Rewind" button in the hero.
- **M5: focus after the story.** The opener is remembered when entering the story and refocused after closing (falls back to `#main`). Covered by unit and e2e tests.
- **M6: story controls.**
  - Story buttons and the Paused pill have solid backdrops derived from the slide colours.
  - Copy summary is solid #f1f7f2 with ink text.
- **M7:** `--on-danger` is #1a0602 in dark and #fff in light.
- **M8:** each wizard step focuses its heading (`tabindex=-1`) and scrolls it into view.
- **M9:** calendar labels use a spacer item, so the rows are correct, and the calendar scrolls to today on load.

**Minors**
- **Rhythm charts:**
  - The hour heatmap is a real `<table>` with a caption and row and column headers.
  - Bar charts are one tab stop, with arrow, Home and End keys and `aria-activedescendant`.
  - Scrollers are focusable regions.
- **Albums strip:** focusable, with a label.
- **Artist links** have a larger hit area (`::after`).
- **Story keyboard:**
  - Arrow keys in the year picker don't change slides.
  - Tab is trapped in the player.
  - Next is disabled on the last slide, so it can't close the story by accident.
- **Live region:** only manual navigation announces "Slide n of m: label"; auto-advance stays silent.
- **Copying:** has an `execCommand` fallback and a status message when blocked.
- **Document titles:** set per page ("Your Rewind", artist name, …).
- **Settings:** labelled in the nav (visually hidden on phones, initial avatar).
- **Spotify outages:** show the backend detail text.
- **Delete dialog:** focuses the input.
- **Touch targets:** the toggle is 76×44, legend squares are 16 px, and the explicit badge and labels are bigger.

**Polish**
- The recent story is titled "Your last 4 weeks".
- Switching year keeps the previous story (`keepPreviousData`).
- Explore's pager stays on one row with icon buttons.

**Deferred**
- **Auto-advance under reduced motion:** needs a product decision between starting paused and using longer durations. Animations are already off.
- **`theme-color` meta and safe-area insets** in the top bar and in landscape: these need testing on real iOS standalone mode, which this sandbox doesn't have.
- **Story "ring" card on the dashboard:** the hero button and the top-bar icon already cover the entry point.
- **"Around the clock" empty space on mobile:** part of the radial-clock rework (see the desktop review).
- **Tap-to-show values on calendar cells:** needs a touch tooltip pattern. Values are available to screen readers and on hover.
