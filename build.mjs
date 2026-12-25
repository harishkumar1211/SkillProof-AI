import fs from "node:fs";
import { build } from "esbuild";
import { createAvatar } from "@dicebear/core";
import * as notionists from "@dicebear/notionists";
fs.mkdirSync("static", { recursive: true });
for (let [name, seed, background] of [
  ["Maya", "Lilly", "ffdfbd"],
  ["Leo", "James", "cfdfff"],
  ["Zoe", "Mia", "f6d2e6"],
  ["profile", "Kai", "bbecd7"],
]) {
  fs.writeFileSync(
    "static/" + name + ".svg",
    createAvatar(notionists, {
      seed,
      backgroundColor: [background],
      scale: 100,
    }).toString(),
  );
}
fs.copyFileSync(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
  "static/inter.woff2",
);
for (let name of [
  "base",
  "editor",
  "basic-languages/sql",
  "basic-languages/python",
  "loader.js",
])
  fs.cpSync("node_modules/monaco-editor/min/vs/" + name, "static/vs/" + name, {
    recursive: true,
  });
await build({
  entryPoints: ["web/index.jsx"],
  bundle: true,
  minify: true,
  outfile: "static/app.js",
  define: { "process.env.NODE_ENV": '"production"' },
});
