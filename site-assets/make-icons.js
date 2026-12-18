// Draws every icon from one mascot: a chip (tech) in headphones (live music) running in sneakers (fitness).
//   node site-assets/make-icons.js             website icons in site-assets/
//   node site-assets/make-icons.js --android   also (on the app branch) the Android
// launcher icons, the iOS icon at their exact pixel sizes, the Android 12+ splash icon, and the older full-screen splash images.
// Everything is drawn from vectors at the final size, so nothing gets stretched (the old 192 px layers did).
const fs = require("fs");
const path = require("path");
const sharp = require("sharp");

const ROOT = path.join(__dirname, "..");
const INK = "#111111", RED = "#e04a2f", BLUE = "#4d6bff", ACID = "#e8ff3a";

// the mascot on a 100-unit grid; everything sits within 42 units of (50, 52), so circle masks never cut it
const MASCOT = `
<path d="M12 46H21M9 54H20M13 62H21" stroke="#fff" stroke-width="3" stroke-linecap="round" opacity=".45"/>
<path d="M44 66L38 75L31 78" fill="none" stroke="${BLUE}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M56 66L63 73L66 81" fill="none" stroke="${BLUE}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M25 76h8a3 3 0 0 1 0 6h-8a3 3 0 0 1 0-6z" fill="#fff"/>
<path d="M63 80h9a3 3 0 0 1 0 6h-9a3 3 0 0 1 0-6z" fill="#fff"/>
<rect x="26" y="53" width="5" height="3.5" rx="1" fill="${RED}"/><rect x="26" y="60" width="5" height="3.5" rx="1" fill="${RED}"/>
<rect x="69" y="53" width="5" height="3.5" rx="1" fill="${RED}"/><rect x="69" y="60" width="5" height="3.5" rx="1" fill="${RED}"/>
<rect x="30" y="30" width="40" height="38" rx="9" fill="${RED}"/>
<path d="M29 40Q50 10 71 40" fill="none" stroke="${ACID}" stroke-width="5" stroke-linecap="round"/>
<rect x="23" y="34" width="9" height="15" rx="4" fill="${ACID}"/><rect x="68" y="34" width="9" height="15" rx="4" fill="${ACID}"/>
<circle cx="43" cy="46" r="5.5" fill="#fff"/><circle cx="57" cy="46" r="5.5" fill="#fff"/>
<circle cx="44.5" cy="45" r="2.6" fill="${INK}"/><circle cx="58.5" cy="45" r="2.6" fill="${INK}"/>
<path d="M44 56Q50 61 56 56" fill="none" stroke="${INK}" stroke-width="2.5" stroke-linecap="round"/>`;

// favicon: just the head, drawn bolder (tab icons are 16-32 px, where legs and speed lines turn to mush)
const HEAD = `
<path d="M14 44Q50 -6 86 44" fill="none" stroke="${ACID}" stroke-width="9" stroke-linecap="round"/>
<rect x="20" y="22" width="60" height="58" rx="14" fill="${RED}"/>
<rect x="7" y="36" width="16" height="28" rx="7" fill="${ACID}"/><rect x="77" y="36" width="16" height="28" rx="7" fill="${ACID}"/>
<circle cx="38" cy="46" r="10" fill="#fff"/><circle cx="62" cy="46" r="10" fill="#fff"/>
<circle cx="40.5" cy="45" r="5" fill="${INK}"/><circle cx="64.5" cy="45" r="5" fill="${INK}"/>
<path d="M38 64Q50 73 62 64" fill="none" stroke="${INK}" stroke-width="5" stroke-linecap="round"/>`;
// the mascot scaled by s around the centre of a 100-unit square
const placed = (s) => `<g transform="translate(${50 - 50 * s} ${50 - 52 * s}) scale(${s})">${MASCOT}</g>`;
const svg = (body, { bg, rx = 0, w = 100, h = 100, vb = "0 0 100 100" } = {}) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${vb}">` +
  (bg ? `<rect x="0" y="0" width="100" height="100" rx="${rx}" fill="${bg}"/>` : "") + body + `</svg>`;

async function png(svgText, px, out, h = px) {
  fs.mkdirSync(path.dirname(out), { recursive: true });
  await sharp(Buffer.from(svgText), { density: 72 * Math.max(px, h) / 100 * 4 }).resize(px, h).png().toFile(out);
}

(async () => {
  const SA = path.join(ROOT, "site-assets");
  // website: favicon, install icons, share image
  const tile = svg(placed(0.95), { bg: INK, rx: 22 });
  fs.writeFileSync(path.join(SA, "mascot.svg"), svg(MASCOT));
  const fav = svg(`<g transform="translate(3 5) scale(.94)">${HEAD}</g>`, { bg: INK, rx: 22 });
  fs.writeFileSync(path.join(SA, "favicon.svg"), fav);
  await png(fav, 48, path.join(SA, "favicon-48.png"));
  await png(tile, 192, path.join(SA, "icon-192.png"));
  await png(tile, 512, path.join(SA, "icon-512.png"));
  await png(svg(placed(0.95), { bg: INK }), 180, path.join(SA, "apple-touch-icon.png"));   // iOS rounds it itself
  await png(svg(placed(0.74), { bg: INK }), 512, path.join(SA, "icon-maskable-512.png"));  // Android web install: cropped to any shape
  // share preview: no list of where events come from (the user keeps sources private)
  const og = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<rect width="1200" height="630" fill="${INK}"/>
<g transform="translate(50 120) scale(3.9)">${placed(1)}</g>
<text x="480" y="270" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-weight="700" font-size="88" fill="#ececE8" letter-spacing="-3">Namma Events</text>
<text x="483" y="335" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="30" fill="#a9a9a4">Tech meetups, runs and big gigs in Bengaluru</text>
<g font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="28" font-weight="700">
<rect x="483" y="385" width="112" height="46" rx="23" fill="${RED}"/><text x="539" y="417" text-anchor="middle" fill="#fff">Tech</text>
<rect x="609" y="385" width="134" height="46" rx="23" fill="${BLUE}"/><text x="676" y="417" text-anchor="middle" fill="#fff">Fitness</text>
<rect x="757" y="385" width="104" height="46" rx="23" fill="${ACID}"/><text x="809" y="417" text-anchor="middle" fill="${INK}">Live</text>
</g></svg>`;
  fs.writeFileSync(path.join(SA, "og.svg"), og);
  await sharp(Buffer.from(og), { density: 144 }).resize(1200, 630).png().toFile(path.join(SA, "og.png"));
  console.log("website icons written");

  const RES = path.join(ROOT, "android", "app", "src", "main", "res");
  if (!process.argv.includes("--android") || !fs.existsSync(RES)) return;
  const DENS = { mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 };
  for (const [d, k] of Object.entries(DENS)) {
    const dir = path.join(RES, `mipmap-${d}`);
    // adaptive icon layers: 108 dp, artwork inside the 66 dp safe circle (Android crops to circle/squircle)
    await png(svg(placed(0.73)), 108 * k, path.join(dir, "ic_launcher_foreground.png"));
    await png(svg("", { bg: INK }), 108 * k, path.join(dir, "ic_launcher_background.png"));
    // pre-Android-8 launchers: a finished 48 dp icon
    await png(svg(placed(0.92), { bg: INK, rx: 22 }), 48 * k, path.join(dir, "ic_launcher.png"));
    await png(svg(placed(0.84), { bg: INK, rx: 50 }), 48 * k, path.join(dir, "ic_launcher_round.png"));
    // Android 12+ opening screen: 288 dp icon, shown inside a 192 dp circle on the window background
    await png(svg(placed(0.78)), 288 * k, path.join(RES, `drawable-${d}`, "splash_icon.png"));
  }
  fs.rmSync(path.join(RES, "mipmap-ldpi"), { recursive: true, force: true });
  const adaptive = `<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/ic_launcher_background" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
    <monochrome android:drawable="@mipmap/ic_launcher_foreground" />
</adaptive-icon>
`;
  for (const n of ["ic_launcher.xml", "ic_launcher_round.xml"]) fs.writeFileSync(path.join(RES, "mipmap-anydpi-v26", n), adaptive);
  // full-screen splash images (Android before 12, and iOS): the mascot centred on ink, at each file's own size
  const IOS = path.join(ROOT, "ios", "App", "App", "Assets.xcassets");
  const splashes = fs.readdirSync(RES).filter((x) => x.startsWith("drawable")).map((d) => path.join(RES, d, "splash.png"));
  if (fs.existsSync(path.join(IOS, "Splash.imageset")))
    for (const f of fs.readdirSync(path.join(IOS, "Splash.imageset"))) if (f.endsWith(".png")) splashes.push(path.join(IOS, "Splash.imageset", f));
  for (const f of splashes) {
    if (!fs.existsSync(f)) continue;
    const { width: w, height: h } = await sharp(f).metadata();
    const s = Math.min(w, h) * 0.34;   // mascot box, in px
    const body = `<rect width="${w}" height="${h}" fill="${INK}"/><g transform="translate(${(w - s) / 2} ${(h - s) / 2}) scale(${s / 100})">${placed(1)}</g>`;
    await sharp(Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">${body}</svg>`)).png().toFile(f + ".tmp");
    fs.renameSync(f + ".tmp", f);
  }
  // iOS home-screen icon: one 1024 px square, no transparency (iOS rounds the corners)
  const ios = path.join(IOS, "AppIcon.appiconset", "AppIcon-512@2x.png");
  if (fs.existsSync(ios)) await sharp(Buffer.from(svg(placed(0.92), { bg: INK })), { density: 72 * 10.24 * 2 })
    .resize(1024, 1024).flatten({ background: INK }).removeAlpha().png().toFile(ios + ".tmp").then(() => fs.renameSync(ios + ".tmp", ios));
  console.log("app icons and splashes written");
})();
