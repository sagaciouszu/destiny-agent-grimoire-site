// Central nav model for the site header.
//
// `_data` is evaluated without the current `page`, so the template computes
// `current` by comparing each item's `url` to `page.url` at render time. Each
// dropdown carries:
//   label         - the <summary> text
//   activeSection - the page `section` value that marks this dropdown open
//   items         - ordered { label, url } entries
//
// The static dropdowns (Grimoire, Troubleshooting, Wiki) and the fixed
// Personas items live here so the header no longer maintains inline link
// lists. The live persona roster (from _data/agents) and the placeholder
// count are appended in the template after the fixed items.
module.exports = {
  grimoire: {
    label: "The Grimoire",
    activeSection: "grimoire",
    items: [
      { label: "Search", url: "/search/" },
      { label: "Overview", url: "/grimoire/" },
      { label: "Install", url: "/grimoire/install/" },
      { label: "Connect an AI", url: "/grimoire/mcp/" },
      { label: "Limits and provenance", url: "/grimoire/limits/" },
    ],
  },
  personas: {
    label: "Personas",
    activeSection: "personas",
    items: [
      { label: "Overview", url: "/personas/" },
      { label: "Install", url: "/personas/install/" },
      { label: "Use another app", url: "/personas/platforms/" },
    ],
  },
  troubleshooting: {
    label: "Troubleshooting",
    activeSection: "troubleshooting",
    items: [
      { label: "Symptoms", url: "/troubleshooting/" },
      { label: "For Experts", url: "/troubleshooting/experts/" },
    ],
  },
  wiki: {
    label: "Wiki",
    activeSection: "wiki",
    items: [
      { label: "Wiki home", url: "/wiki/" },
      { label: "Getting Started", url: "/wiki/getting-started/" },
      { label: "Everyday Queries", url: "/wiki/everyday-queries/" },
      { label: "Reference Commands", url: "/wiki/reference-commands/" },
    ],
  },
  about: {
    label: "About",
    url: "/about/",
  },
  github: {
    label: "GitHub",
    url: "https://github.com/sagaciouszu/destiny-agent-grimoire",
    ariaLabel: "GitHub repository",
    title: "GitHub repository",
  },
};