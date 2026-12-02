// Canonical page list for sitemap.xml. Add new top-level pages here; agent
// pages are appended from the roster automatically, and the wiki book pages
// from the nav file scripts/sync-wiki.py generates.
const agents = require("./agents.js");
const demo = require("./try.js");
const wiki = require("./wiki-nav.json");

const pages = [
  "/",
  "/about/",
  "/troubleshooting/",
  "/troubleshooting/experts/",
  "/search/",
  "/grimoire/",
  "/grimoire/install/",
  "/grimoire/mcp/",
  "/grimoire/limits/",
  "/personas/",
  "/personas/install/",
  "/personas/platforms/",
  "/personas/build/",
];

module.exports = pages
  .concat(agents.map((agent) => `/personas/${agent.id}/`))
  .concat(["/try/"])
  .concat(demo.beats.map((beat) => `/try/${beat.story}/${beat.id}/`))
  .concat(wiki.map((entry) => entry.permalink));
