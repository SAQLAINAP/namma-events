// Namma Auto: a Bengaluru auto rickshaw with a face. Drawn on a 200-unit grid; it fills x 6-194, y 22-191.
//   auto()                     marigold garland on the windscreen, the everyday look
//   auto("tech"|"fit"|"live")  glasses, headband, headphones
//   auto(kit, true)            the small version for 16-48 px: fewer and bolder parts
const WHEEL = "#343a46", YELLOW = "#ffc31f", GREEN = "#0c8a4d", GLASS = "#17202b", PINK = "#ff4f8b", RED = "#ef3b2d", BLUE = "#38b6ff";
const eye = (x, r, p) => `<circle cx="${x}" cy="81" r="${r}" fill="#fff"/><circle cx="${x + 2}" cy="80" r="${p}" fill="#15130f"/><circle cx="${+(x + 2 + p * .36).toFixed(1)}" cy="${+(80 - p * .4).toFixed(1)}" r="${+(p * .34).toFixed(1)}" fill="#fff"/>`;
const GARLAND = [[51, 75], [54.5, 65], [60.5, 56.5], [69, 50.5], [79, 46.8], [89.5, 45], [100, 44.5], [110.5, 45], [121, 46.8], [131, 50.5], [139.5, 56.5], [145.5, 65], [149, 75]]
  .map(([x, y], i) => `<circle cx="${x}" cy="${y}" r="5.6" fill="${i % 2 ? "#ffb000" : "#ff7a1a"}"/>`).join("");
// what goes behind the eyes, and what goes in front of everything
const under = (kit, mini) => ({
  garland: mini ? "" : GARLAND,
  tech: mini ? "" : `<path d="M100 22V9" stroke="${WHEEL}" stroke-width="5"/><circle cx="100" cy="8" r="6.5" fill="${PINK}"/>`,
  fit: `<path d="M36.500 72C41 58 48 47 58 39Q79 26 100 26T142 39C152 47 159 58 163.500 72L153 78C146 58 128 46 100 46S54 58 47 78Z" fill="${RED}"/><path d="M41.500 75C52 48 74 36.500 100 36.500S148 48 158.500 75" fill="none" stroke="#fff" stroke-width="${mini ? 6 : 4.5}"/>`,
  live: `<path d="M29 92C24 36 54 12 100 12S176 36 171 92" fill="none" stroke="${PINK}" stroke-width="${mini ? 15 : 11}"/>`,
})[kit] || "";
const over = (kit, mini) => ({
  tech: `<g fill="none" stroke="${BLUE}" stroke-width="${mini ? 8 : 5.5}"><circle cx="76" cy="81" r="22"/><circle cx="124" cy="81" r="22"/>${mini ? "" : `<path d="M54 78L46 75M146 78L154 75" stroke-linecap="round"/>`}</g>`,
  live: `<rect x="13" y="70" width="29" height="50" rx="14" fill="${PINK}"/><rect x="158" y="70" width="29" height="50" rx="14" fill="${PINK}"/>${mini ? "" : `<rect x="10" y="81" width="11" height="28" rx="5.5" fill="#c92563"/><rect x="179" y="81" width="11" height="28" rx="5.5" fill="#c92563"/>`}`,
})[kit] || "";
const mirrors = (mini) => `<path d="M37 98L22 84M163 98L178 84" stroke="${WHEEL}" stroke-width="7" stroke-linecap="round"/><rect x="6" y="56" width="22" height="33" rx="9" fill="${YELLOW}"/><rect x="172" y="56" width="22" height="33" rx="9" fill="${YELLOW}"/>${mini ? "" : `<rect x="11" y="61.500" width="12" height="22" rx="5" fill="#d9f1ff"/><rect x="177" y="61.500" width="12" height="22" rx="5" fill="#d9f1ff"/>`}`;
const body = (mini) => `<rect x="36" y="146" width="25" height="35" rx="9" fill="${WHEEL}"/><rect x="139" y="146" width="25" height="35" rx="9" fill="${WHEEL}"/><path d="M32 92H168L172 134Q173 164 146 165H54Q27 164 28 134Z" fill="${GREEN}"/>${mini ? "" : `<path d="M151 92H168L172 134Q173 164 146 165H128Q152 160 153 132Z" fill="#086f3d"/>`}<path d="M31 106C26 48 53 22 100 22S174 48 169 106Z" fill="${YELLOW}"/>${mini ? "" : `<path d="M128 25.500C158 35 172 62 169 106H155C158 66 150 42 128 25.500Z" fill="#f0a200"/><path d="M46 60C52 45 63 36 78 32" fill="none" stroke="#fff1bd" stroke-width="6" stroke-linecap="round"/>`}<path d="M45 101C43 62 61 43 100 43S157 62 155 101Q154.500 109 147 109H53Q45.500 109 45 101Z" fill="${GLASS}"/>`;
const face = (mini) => eye(76, mini ? 21 : 20, mini ? 13 : 12) + eye(124, mini ? 21 : 20, mini ? 13 : 12);
const front = (mini) => (mini
  ? `<circle cx="49" cy="130" r="9" fill="#ff8a1f"/><circle cx="151" cy="130" r="9" fill="#ff8a1f"/><path d="M70 121H130Q128 150 100 150T70 121Z" fill="#fff"/>`
  : `<circle cx="50" cy="128" r="8" fill="#ff8a1f"/><circle cx="150" cy="128" r="8" fill="#ff8a1f"/><circle cx="48" cy="125.500" r="2.600" fill="#ffd9a8"/><circle cx="148" cy="125.500" r="2.600" fill="#ffd9a8"/><path d="M72 120H128Q127 149 100 149T72 120Z" fill="#0b2c1c"/><path d="M82 140Q91 132 100 137Q109 132 118 140Q111 149 100 149T82 140Z" fill="#ff6b6b"/><path d="M74 120H126L124 127.500H76Z" fill="#fff"/>`)
  + `<path d="M80 166Q80 153 100 153T120 166V172H80Z" fill="#086b3a"/><rect x="87" y="160" width="26" height="31" rx="10" fill="${WHEEL}"/>`;
const tidy = (s) => s.replace(/(\.\d*?)0+(?=["\sA-Za-z,-])/g, "$1").replace(/\.(?=["\sA-Za-z,-])/g, "");
const auto = (kit = "garland", mini = false) => tidy((kit === "live" ? "" : mirrors(mini)) + body(mini) + under(kit, mini) + face(mini) + over(kit, mini) + front(mini));
// one drawing for the page header, with both outfits in it: CSS shows the one for the section you are in
const headerMark = () => tidy(mirrors(true) + body(true) + `<g class="k-fit">${under("fit", true)}</g>` + face(true) + `<g class="k-tech">${over("tech", true)}</g>` + front(true));
// one colour with real holes, for Android's themed icons (they keep only the shape and repaint it)
const mono = () => `<defs><mask id="m"><rect width="200" height="200" fill="#fff"/><path d="M45 101C43 62 61 43 100 43S157 62 155 101Q154.5 109 147 109H53Q45.5 109 45 101Z" fill="#000"/><circle cx="76" cy="81" r="21" fill="#fff"/><circle cx="124" cy="81" r="21" fill="#fff"/><circle cx="78" cy="80" r="11" fill="#000"/><circle cx="126" cy="80" r="11" fill="#000"/><path d="M70 121H130Q128 150 100 150T70 121Z" fill="#000"/></mask></defs><g mask="url(#m)">${mirrors(true)}${body(true)}<rect x="87" y="160" width="26" height="31" rx="10" fill="#fff"/></g>`
  .replace(/(fill|stroke)="(?:#343a46|#ffc31f|#0c8a4d|#17202b)"/g, '$1="#fff"');
module.exports = { auto, headerMark, mono };
