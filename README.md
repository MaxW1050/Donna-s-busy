# Federal bill tracker

A static website that tracks bills in the 119th U.S. Congress. Each bill gets a progress bar that fills as it moves from introduction to the President's signature. It needs no build step, no server and no API key.

## Files

```
index.html      Page structure
css/styles.css  All styling (light and dark themes)
js/app.js       Rendering, search, filter, sort, tooltips
data/bills.js   The bill data. This is the file you edit.
```

## View it locally

Double-click `index.html`. It works straight from disk.

## Add or update a bill

Open `data/bills.js`.

- **New bill:** copy one `{ ... }` block inside `BILLS`, paste it below the others and edit the fields. `id` must be unique, with no spaces (for example `hr1234`).
- **Bill moved forward:** change `stage`, `updated`, the matching line in `tips` and `next`, and add an entry to the end of `events`.
- Set `AS_OF` at the top to the date you checked.

`stage` can be `introduced`, `committee`, `first`, `second`, `cleared` or `law`.

## Put it online

Any static host works. Upload the whole folder as it is.

**GitHub Pages**
1. Create a new repository on GitHub and upload these files (keep the folders).
2. Go to Settings → Pages, set Source to "Deploy from a branch", pick `main` and `/ (root)`, then save.
3. Your site appears at `https://<your-username>.github.io/<repo-name>/` within a minute or two.

**Netlify**: go to app.netlify.com/drop and drag the folder onto the page.

## Sharing links

- `#s4631` at the end of the URL jumps to that bill and highlights it.
- Search, chamber filter and sort are kept in the URL (for example `?chamber=senate`), so a filtered view can be shared.
