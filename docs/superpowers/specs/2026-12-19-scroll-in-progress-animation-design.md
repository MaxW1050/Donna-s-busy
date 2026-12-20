# Progress line animates in as a bill scrolls into view

## Intent
Give scrolling a little dynamism: when a bill's progress line first comes into view, the grey track fills with
purple up to the bill's stage, and a halo marks where it lands. After that, everything is as it is today.

## Goals
- The line fills quickly (half a second from Introduced to President; shorter for bills that haven't gone as far), with a glowing spark at its leading edge.
- Each reached station lights up as the line passes it; its label brightens with it.
- When the line reaches the waiting station (or the red-orange station of a vetoed or rejected bill), a halo about
  three times as strong as the idle pulse fires once (bigger, near-full opacity, glow, two rings). The popup fades in after.
- Then the normal idle pulse resumes. Nothing replays while the bill stays in view.
- It plays only when a bill comes into view from the bottom, i.e. when scrolling down. A bill that comes into view from
  the top (scrolling up) is drawn finished, with no animation. Once a bill has left the screen it is armed again, so
  scrolling down to it a second time plays it again.

## Non-goals
- No replay while a bill stays on screen, including when search or filters re-render the list.
- No change to the progress data, stages or the idle pulse itself.

## Constraints
- Static site, no build step, no dependencies: CSS animation plus one IntersectionObserver.
- `prefers-reduced-motion` and browsers without IntersectionObserver show the finished state at once.

## Approaches considered
1. Scroll-linked (line follows scroll position): playful but hard to read at speed, and fights the "quickly" ask.
2. Time-based one-shot, triggered when the card enters view (chosen): simple, predictable, easy to keep calm.
3. Replay on every re-entry from either side: tiring when scrolling back up through a long list.

## Design (my calls where the request was silent)
- A meter below the screen is "armed" (shown empty) and plays once it is about a third visible. One above the screen is
  drawn finished. Leaving the screen re-sorts it into one or the other, by which side it left from.
- Timing per meter: 0.125s per segment (0.5s for the whole line, Introduced to President; never under 0.2s), linear, so
  each station's delay is its share of that duration.
- Bills on screen when search or filters re-render the list are drawn finished in place (no replay). A companion line animates the first time it is opened.
- The old page-load fill (all bills at once, mostly off-screen) is replaced.

## Addendum: outcome colors
- When the halo peaks, the whole line (fill and reached stations) shifts from purple to green (signed into law, or a veto
  overridden) or electric red (a final no), swelling about 1.6x in thickness and settling back. A bill in progress stays purple.
- Red means final only. A veto Congress can still override gets an orange ring and a purple line, not red.
  A veto is final when the Congress has ended or the watchlist sets `vetoFinal`; `rejected` (voted down) is final.
- A signed bill has no waiting station, so its President station gets the halo, in green.
- The shift runs on a registered `--tone` color so it blends. The finished state keeps the outcome color.
- Timing: the halo is purple and grows at full strength to its largest size (about 0.8s after it fires). From that peak it
  fades, and at the same moment the halo ring, the line, the reached stations and a final-no station's ring all blend to the
  outcome color together, while the line swells.
- Halo size: the big halo's rings grow to about 2.95x and 2.14x the station (a third smaller than the first pass: 4.4x and 3.2x).
- Smoothness: no pause at the halo's peak. The halo is one 1.5s motion that keeps growing and fading; the color blend and the line's swell run 0.9s (eased) from the peak, so the ring is still visible, mid-fade, while it changes color.
- Revised timing: the big halo swells to full size in about 0.56s, then recedes back to the station over the next second. The color blend (0.9s, eased) and the line's swell start at that peak, so the shift happens while the halo is receding, not after it.
- No stall: the halo is one sampled arc played linearly: it shoots out to about 2.95x by 0.48s, turns straight into the recede (no plateau at the top) and is back at the station at 1.6s, where the idle pulse starts at once (no gap at the bottom). The 1.25s color blend starts 0.15s after the halo fires, so it is already in motion at the peak, and the line's swell peaks with the halo.
- Smoothness fixes: the inner ring runs in lockstep with the outer one (a 0.12s lag made the two peaks overlap and read as a hold at the top), and the halo animates only size and transparency (no glow animation), so it can run off the main thread while the page is scrolling.
- Final halo: back to the original grow-and-fade burst (ease-out growth over 1.3s, an even 1s fade, an echo ring 0.12s later), a third smaller (2.95x and 2.14x). The shrink-back version had to turn around while still bright, which read as a stall. The 0.9s color blend starts 0.1s after the halo fires, so the ring, still visible, changes color with the line while the halo expands and fades.
- A final no (voted down, or a veto that stands) has a solid station and no idle pulse, since nothing is pending. A veto that can still be overridden keeps the hollow, pulsing orange ring.
