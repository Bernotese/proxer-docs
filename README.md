# Proxer documentation

The source of the documentation of [Proxer](https://github.com/Bernotese/proxer), published at
<https://bernotese.github.io/proxer-docs/>.

The site is built with [Astro Starlight](https://starlight.astro.build). Pages are MDX files in
`src/content/docs/`, the navigation is `sidebar.mjs`, the look is `src/styles/proxer.css`.

```bash
npm ci
npm run dev        # http://localhost:4321/proxer-docs/
npm run check      # the writing rules a build does not check
npm run build      # builds into dist/ and checks every internal link
```

The other repositories of the project:

- [proxer](https://github.com/Bernotese/proxer): Proxer itself, with the notes for its developers in `docs/`
- [proxer-hub](https://github.com/Bernotese/proxer-hub): the modules, images and apps Proxer installs, to browse at
  <https://bernotese.github.io/proxer-hub/>

How pages are written, named and illustrated is in [CONTRIBUTING.md](CONTRIBUTING.md). Every push to `main`
publishes the site (`.github/workflows/docs.yml`).

| Where | What |
|-------|------|
| `src/content/docs/<section>/<page>.mdx` | the pages |
| `sidebar.mjs` | the navigation: every page has one place there |
| `src/components/` | `Shot` (screenshot in light and dark), `Diagram`, `Lamp`, `Ui` |
| `src/diagrams/` | diagrams drawn as SVG, colored by the page |
| `public/shots/` | screenshots, `<name>-light.png` and `<name>-dark.png` |
| `scripts/check.mjs` | checks of the text |

## License

[Apache License 2.0](LICENSE), like Proxer.
