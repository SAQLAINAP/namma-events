// Draws every icon from one mascot, Namma Auto (site-assets/mascot.js).
//   node site-assets/make-icons.js             website icons in site-assets/
//   node site-assets/make-icons.js --android   also (on the app branch) the Android
// launcher icons, the iOS icon at their exact pixel sizes, the Android 12+ splash icon, and the older full-screen splash images.
// Everything is drawn from vectors at the final size, so nothing gets stretched (the old 192 px layers did).
const fs = require("fs");
const path = require("path");
const sharp = require("sharp");

const ROOT = path.join(__dirname, "..");
const { auto, mono } = require("./mascot.js");
const SKY = "#7ccbff";

// the mascot scaled by s around the centre of a 100-unit square; at s = 1 it spans the full width
const placed = (s, kit = "garland", mini = false) => `<g transform="translate(${+(50 - 53 * s).toFixed(2)} ${+(50 - 56.5 * s).toFixed(2)}) scale(${+(0.53 * s).toFixed(4)})">${auto(kit, mini)}</g>`;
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
  const tile = svg(placed(0.86), { bg: SKY, rx: 22 });
  fs.writeFileSync(path.join(SA, "mascot.svg"), svg(auto(), { vb: "0 0 200 200" }));
  // tab icons are 16-32 px: the small version, no tile, as large as it can be
  const fav = svg(placed(1, "garland", true));
  fs.writeFileSync(path.join(SA, "favicon.svg"), fav);
  await png(fav, 48, path.join(SA, "favicon-48.png"));
  await png(tile, 192, path.join(SA, "icon-192.png"));
  await png(tile, 512, path.join(SA, "icon-512.png"));
  await png(svg(placed(0.84), { bg: SKY }), 180, path.join(SA, "apple-touch-icon.png"));   // iOS rounds it itself
  await png(svg(placed(0.7), { bg: SKY }), 512, path.join(SA, "icon-maskable-512.png"));  // Android web install: cropped to any shape
  // share preview: no list of where events come from (the user keeps sources private)
  const at = (kit, x, y, k) => `<g transform="translate(${x} ${y}) scale(${k})">${auto(kit)}</g>`;
  const og = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<rect width="1200" height="630" fill="#ffd75e"/><rect y="498" width="1200" height="132" fill="#5b6270"/>
<path d="M0 566H1200" stroke="#ffd75e" stroke-width="7" stroke-dasharray="64 44"/>
<text x="70" y="128" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-weight="700" font-size="92" fill="#15130f" letter-spacing="-3.500">Namma Events</text>
<text x="74" y="182" font-family="Helvetica Neue, Helvetica, Arial, sans-serif" font-size="34" fill="#15130f">Tech meetups, runs and big gigs in Bengaluru</text>
${at("tech", 84, 232, 1.6)}${at("fit", 440, 232, 1.6)}${at("live", 796, 232, 1.6)}
</svg>`;
  fs.writeFileSync(path.join(SA, "og.svg"), og);
  await sharp(Buffer.from(og), { density: 144 }).resize(1200, 630).png().toFile(path.join(SA, "og.png"));
  console.log("website icons written");

  const RES = path.join(ROOT, "android", "app", "src", "main", "res");
  if (!process.argv.includes("--android") || !fs.existsSync(RES)) return;
  const DENS = { mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 };
  for (const [d, k] of Object.entries(DENS)) {
    const dir = path.join(RES, `mipmap-${d}`);
    // adaptive icon layers: 108 dp, artwork inside the 66 dp safe circle (Android crops to circle/squircle)
    await png(svg(placed(0.54)), 108 * k, path.join(dir, "ic_launcher_foreground.png"));
    await png(svg(`<g transform="translate(21.4 19.5) scale(.286)">${mono()}</g>`), 108 * k, path.join(dir, "ic_launcher_monochrome.png"));
    await png(svg("", { bg: SKY }), 108 * k, path.join(dir, "ic_launcher_background.png"));
    // pre-Android-8 launchers: a finished 48 dp icon
    await png(svg(placed(0.86), { bg: SKY, rx: 22 }), 48 * k, path.join(dir, "ic_launcher.png"));
    await png(svg(placed(0.72), { bg: SKY, rx: 50 }), 48 * k, path.join(dir, "ic_launcher_round.png"));
    // Android 12+ opening screen: 288 dp icon, shown inside a 192 dp circle on the window background
    await png(svg(placed(0.58)), 288 * k, path.join(RES, `drawable-${d}`, "splash_icon.png"));
  }
  fs.rmSync(path.join(RES, "mipmap-ldpi"), { recursive: true, force: true });
  const adaptive = `<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/ic_launcher_background" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
    <monochrome android:drawable="@mipmap/ic_launcher_monochrome" />
</adaptive-icon>
`;
  for (const n of ["ic_launcher.xml", "ic_launcher_round.xml"]) fs.writeFileSync(path.join(RES, "mipmap-anydpi-v26", n), adaptive);
  // full-screen splash images (Android before 12, and iOS): the mascot centred on sky, at each file's own size
  const IOS = path.join(ROOT, "ios", "App", "App", "Assets.xcassets");
  const splashes = fs.readdirSync(RES).filter((x) => x.startsWith("drawable")).map((d) => path.join(RES, d, "splash.png"));
  if (fs.existsSync(path.join(IOS, "Splash.imageset")))
    for (const f of fs.readdirSync(path.join(IOS, "Splash.imageset"))) if (f.endsWith(".png")) splashes.push(path.join(IOS, "Splash.imageset", f));
  for (const f of splashes) {
    if (!fs.existsSync(f)) continue;
    const { width: w, height: h } = await sharp(f).metadata();
    const s = Math.min(w, h) * 0.34;   // mascot box, in px
    const body = `<rect width="${w}" height="${h}" fill="${SKY}"/><g transform="translate(${(w - s) / 2} ${(h - s) / 2}) scale(${s / 100})">${placed(1)}</g>`;
    await sharp(Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">${body}</svg>`)).png().toFile(f + ".tmp");
    fs.renameSync(f + ".tmp", f);
  }
  // iOS home-screen icon: one 1024 px square, no transparency (iOS rounds the corners)
  const ios = path.join(IOS, "AppIcon.appiconset", "AppIcon-512@2x.png");
  if (fs.existsSync(ios)) await sharp(Buffer.from(svg(placed(0.86), { bg: SKY })), { density: 72 * 10.24 * 2 })
    .resize(1024, 1024).flatten({ background: SKY }).removeAlpha().png().toFile(ios + ".tmp").then(() => fs.renameSync(ios + ".tmp", ios));
  console.log("app icons and splashes written");
})();
