## 0.28.0 — Wider creative rotation

- Pick from 73 scenes or a creative wildcard in GalleryOS. Film and album references are wordless and composed for the vertical Frame.
- Across 100 ordinary pictures, 40 use the art deck (including three invented wildcard scenarios), 15 are Birds off duty, 15 alternate artist studies with famous paintings, eight spoof films, seven travel the world, and five each explore history, album sleeves and surreal scenes.
- Each collection cycles independently. The creative director sees previous wildcard ideas in the existing planning call. Style tests, local commissions and special editions do not advance this mix.

## 0.27.0 — Birds off duty

- Every third ordinary generation, starting with the second, rotates through bird stories, artist studies and wordless film spoofs. Pick any of the 15 ideas from Creative style test.
- Broaden everyday settings to include interiors, streets and everyday objects. Keep the existing style deck, local commissions and generation schedule.

## 0.26.1 — Distinct gallery titles

- Resolve repeated generated titles while preserving manually named works.

## 0.26.0 — Garden almanac and collections

- Library and Home give dated default titles a local name without rewriting archives. The creative director supplies a title and caption for new pictures. Renames take priority.
- Open Birds → Garden almanac for monthly activity, yearly first and last dates, gaps, possible returnees and median first morning detections (03:00–10:00 local time). BirdNET matches are provisional. Manual dots indicate separate visual records. Earlier rankings stay usable during background morning-time backfill.
- The next scheduled fresh observation starts the North East series at Tynemouth Priory. Subsequent qualifying editions rotate seven settings at least 14 days apart. No separate image charge for these.
- Special editions use one additional normal generation run at most every 28 days. Scheduled windows crossing 20 Mar, 21 Jun, 22 Sep, 3 Oct or 21 Dec mark the seasons or project anniversary. Dates are calendar markers. New eligible manual sightings against archive history, crossing 100 recorded species and the year's first visually recorded swallow can also trigger a print. Counts include provisional audio records.
- A later idle production tick claims the special once, checks exclusions again and saves it to the Library only. See Schedule for its status. Regular Frame delivery and manual regenerations remain independent.

## 0.25.11 — More varied Frame scenes

- Shuffle all Frame media without repeats within a deck; keep similar styles apart.
- Rotate scene composition and setting independently, with a 30-day cooldown for distinctive garden props.
- Leave existing artwork, the schedule and field-guide illustrations unchanged.

## 0.25.10 — Frame style test choices

- Add Animation and Monochrome to the existing Creative style test picker.

## 0.25.9 — More variety in BirdCanvas Frame artwork

- Add playful cartoons, cel-shaded anime, black-and-white ink and charcoal to the existing artwork rotation.
- Keep the last three style families different and bring in one painterly edition every six, alternating Impressionism with the other painterly styles.
- No changes to the generation schedule, delivery, field-guide illustrations or Mirror bird cards.

## 0.25.8 — Field-guide generation feedback and retries

- Show queued, failed, published and quota states with the last production check and daily attempt count.
- Keep unsuccessful manual requests queued for bounded retries, preserve the two-attempt daily cap and include generation state in diagnostics.
- Prioritise queued manual requests and run guide checks even if the normal production job raises.

## 0.25.7 — Automatic field-guide illustrations

- Scan BirdNET detections on the existing production timer even when GalleryOS is closed.
- Generate and verify missing field-guide illustrations, save 600×600 local default JPEGs, and preserve existing curated images and manual replacements.
- Require 80% detection confidence by default; recheck historic catalogue gaps against BirdNET where possible.
- Limit to two image attempts per local day, one per timer tick, with a persistent usage log and bounded retries.
- Add an explicit GalleryOS generation queue for missing and AI images. Failed reviews retain the previous image.

## 0.25.4 — Raspberry Pi CPU temperature in System Status

- Added the Pi CPU temperature to the existing live System Status health panel and diagnostics JSON, refreshed with the health dashboard.
- Show the measured Celsius value and mark temperatures of 70°C or above as warm and 80°C or above as hot.
- Handle unavailable or malformed thermal sensor data without crashing health reporting, with regression coverage.

## 0.25.3 — GPT-6.1 Sol Creative Director

- Moved the artwork creative-director and prompt-writing role from GPT-5.6 Sol to GPT-6.1 Sol, retaining low reasoning.
- Kept bird selection, verification and image generation on their existing models, preserving cost and artwork workflow.
- Updated legacy creative calls to share the configured model instead of pinning GPT-5.6 Sol.
- Migrated the previously pinned GPT-5.6 Sol default at runtime without touching the Pi's private `.env`, other custom overrides or stored art.
- Added coverage for model selection and kept the generation output format unchanged.

## 0.25.2 — Expanded GalleryOS Field Guide

- Added tap-to-open bird profiles with identification, habitat, diet, UK seasonality, size and conservation metadata where reviewed.
- Added field-guide search, family filters and sorting while retaining custom illustrations and RSPB species links.
- Added personal monthly detection summaries from the existing BirdNET leaderboard cache; manual sightings remain separate and incomplete histories are labelled.
- No change to the daily artwork generation workflow, Frame delivery or stored observations.

## 0.24.0 — Garden Visitor Leaderboard

- Added an interactive Top 10 visitor-frequency chart under Daily Birds in Garden Visitors, with 7-, 30-, 90-day and all-time views.
- Rank birds by the number of separate calendar days heard; report an indicative visitor score (percentage of successfully analysed days).
- Use BirdNET-Go's existing confidence threshold and rejected-detection filter, independent of which birds are excluded from artwork.
- Fetch historical data in one background worker and persist per-day counts under `data/visitor_leaderboard/days/` so remote GalleryOS loads remain responsive and repeated browsing does not rescan history.
- Display backfill progress and provisional scores until all requested days have been analysed; refresh today's observations every five minutes and historical days periodically.
- Never request AI generation or TV/Mirror uploads for the leaderboard.

## 0.23.1 — Generated Health Dashboard Fix

- Corrected the authoritative `code/display.py` page generator to show the live health summary and request health checks when System Status opens. Previously, the unreferenced legacy HTML file had been updated instead, leaving the actual page at "Checking GalleryOS…".
- The generated page now uses the actual release number rather than hard-coding v0.21.6.
- Applied cached gallery and journal thumbnails to the generated phone page, preserving existing bird pages and field-guide functionality.
- Made health checks responsive with a bounded, one-row BirdNET-Go probe instead of a full detection-ledger scan. Failed or slow checks show a retryable warning rather than hanging.
- Added dedicated regression tests for the generated page and BirdNET probe.

## 0.23.0 — System Health and Faster GalleryOS

- Added a compact five-service health summary to the phone dashboard, with detailed BirdNET-Go, generation, Samsung Frame, Mirror sender and nightly backup checks.
- Added bounded, read-only systemd status checks. Missing or unverified services are never reported as healthy.
- Added on-demand 420 × 560 maximum JPEG previews, with versioned cache URLs and lazy loading for gallery and journal lists. Full-resolution artworks remain unchanged.
- Separated 15-second live display polling from full-library refresh, preserving the current hero image unless it actually changes.
- Added regression tests for thumbnail invalidation, path safety and system health reports.

# Changelog

## 0.22.0 — Cost-Optimised Artwork Generation

- Replaced multiple creative-planning API calls with one consolidated GPT-5.6 Sol creative-director call at low reasoning.
- Moved bird selection and post-generation review to GPT-5.6 Luna with reasoning disabled.
- Combined ornithology verification and art critique into one visual review call.
- Added a persistent local species-recognition cache so known birds do not need repeated API descriptions.
- Switched final artwork generation from deprecated GPT Image 1 to GPT Image 2 at medium 1024x1536.
- Preserved rotating subject-balance modes, major-failure-only image retries, gallery metadata and creative-history anti-repetition.
- Stored per-generation model configuration and raw API usage metadata with each artwork for later cost analysis.


## 0.12.0 — BirdNET-Go Production Pipeline

- Added Daily, Monday/Thursday and Weekly collection schedules and a phone control for excluded birds.
- Read BirdNET-Go detections for exact UK-time collection windows; saved species and detection provenance in each artwork.
- Published once per window and saved Frame deliveries for retry without regenerating.
- Limited the TV to ten recorded BirdCanvas uploads while preserving the full Gallery archive.
- Updated headless services, GalleryOS health checks and Python 3.13 multipart upload handling.
- Added production path tests and deployment instructions.

## 0.11.0 — Exhibition Experience

- Replaced the artwork bottom sheet with a full-screen exhibition viewer.
- Artwork images and journal entries open the same exhibition experience.
- Added large hero artwork, contextual narrative, visitor list, creative direction, notes, and previous/next navigation.
- Retained all existing artwork management actions.

## 0.10.0 — Project Baseline and Automated Safety Tests

- Adds automated regression tests covering gallery-library building, metadata editing, artwork deletion and current-artwork protection.
- Adds tests for schedule creation/deletion, artwork-reference cleanup and temporary display overrides.
- Adds tests for display-setting validation and overnight display hours.
- Adds tests for JPG/PNG/WebP upload validation.
- Adds `python code/check_project.py` as the standard project verification command.
- Adds a safe, dry-run-first repository cleanup utility.
- Updates the README, roadmap, changelog and displayed version to match the current application.
- Adds `.gitignore` rules for Python caches, local environments, runtime logs and release ZIP files.

## 0.9.0 — Collection Manager

- Adds collection statistics including artwork, favourite, hidden and storage totals.
- Adds permanent deletion for BirdCanvas and custom artwork.
- Prevents deletion of the current or actively displayed artwork.
- Removes display references and schedules when an artwork is deleted.
- Keeps the previous custom-upload deletion endpoint for compatibility.

## 0.5.1 — Mobile Dashboard

- Replaces the long administration page with a mobile-first Gallery dashboard.
- Adds a large “Currently Showing” artwork card.
- Shows automatic, scheduled and temporary display modes clearly.
- Shows the next expected display change.
- Adds quick actions for Add Artwork, Schedule, Library and Favourites.
- Adds bottom navigation designed for one-handed phone use.

## 0.10.0 — BirdCanvas Stories
- Expanded artwork detail sheets into a curated story view.
- Added mood, visual language, palette, composition and bird-role sections.
- Added editable personal notes stored in each artwork manifest.
- Added previous and next artwork navigation.
- Added automated coverage for artwork notes.
