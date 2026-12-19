# Progress line animates in as a bill scrolls into view

## Intent
Give scrolling a little dynamism: when a bill's progress line first comes into view, the grey track fills with
purple up to the bill's stage, and a halo marks where it lands. After that, everything is as it is today.

## Goals
- The line fills quickly (about 0.5 to 1 second, longer for bills further along), with a glowing spark at its leading edge.
- Each reached station lights up as the line passes it; its label brightens with it.
- When the line reaches the waiting station (or the red-orange station of a vetoed or rejected bill), a halo about
  three times as strong as the idle pulse fires once (bigger, near-full opacity, glow, two rings). The popup fades in after.
- Then the normal idle pulse resumes. Nothing replays while the bill stays in view.

## Non-goals
- No replay when a bill scrolls out and back, or when search or filters re-render the list.
- No change to the progress data, stages or the idle pulse itself.

## Constraints
- Static site, no build step, no dependencies: CSS animation plus one IntersectionObserver.
- `prefers-reduced-motion` and browsers without IntersectionObserver show the finished state at once.

## Approaches considered
1. Scroll-linked (line follows scroll position): playful but hard to read at speed, and fights the "quickly" ask.
2. Time-based one-shot, triggered when the card enters view (chosen): simple, predictable, easy to keep calm.
3. Replay on every re-entry: more motion than asked for, and tiring on a long list.

## Design (my calls where the request was silent)
- A meter is "armed" (shown empty) until it is about a third visible, then plays; the class swap runs the animation.
- Timing per meter: duration = 0.35s + 0.15s per segment, linear, so each station's delay is its share of that duration.
- Seen bills are remembered for the page visit, so re-renders draw them finished. A companion line animates when opened.
- The old page-load fill (all bills at once, mostly off-screen) is replaced.
