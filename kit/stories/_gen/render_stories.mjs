// Rend les slides de story avec le code exact du Story Generator (makeStory), dans Chrome sans écran.
// Usage : node render_stories.mjs --generator generator.html --spec spec.json --out dossier
// spec.json : {"sport":"Snowboard","structure":"3pts","cta":"athlete","slides":[{"text":"...","type":"sondage|explication|cta|null","idx":0,"photo":"chemin/photo.jpg ou vide"}]}
// Sortie : dossier/1.jpg, 2.jpg, 3.jpg (1080x1920, JPEG qualité 92)
import fs from 'node:fs';
import path from 'node:path';
import puppeteer from 'puppeteer-core';

const arg = k => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : null; };
const gen = path.resolve(arg('generator')), spec = JSON.parse(fs.readFileSync(arg('spec'), 'utf8')), out = path.resolve(arg('out'));
fs.mkdirSync(out, { recursive: true });
const chrome = ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].find(p => fs.existsSync(p));
if (!chrome) { console.error('Chrome introuvable'); process.exit(2); }

const slides = spec.slides.map(s => {
  let photo = null;
  if (s.photo) { const b = fs.readFileSync(s.photo); const ext = path.extname(s.photo).toLowerCase(); photo = `data:image/${ext === '.png' ? 'png' : 'jpeg'};base64,${b.toString('base64')}`; }
  return { ...s, photo };
});

const browser = await puppeteer.launch({ executablePath: chrome, headless: true, args: ['--no-sandbox', '--disable-gpu', '--font-render-hinting=none'] });
try {
  const page = await browser.newPage();
  await page.setRequestInterception(true);
  page.on('request', r => (r.url().startsWith('file:') || r.url().startsWith('data:') ? r.continue() : r.abort()));
  await page.goto('file://' + gen, { waitUntil: 'load', timeout: 60000 });
  await page.waitForFunction('typeof makeStory==="function"', { timeout: 20000 });
  const urls = await page.evaluate(async (sp, sl) => {
    state.sport = sp.sport; state.structure = sp.structure || '1bloc'; state.cta = sp.cta || 'athlete';
    const res = [];
    for (const s of sl) {
      const png = await makeStory(s.text, s.type || null, sp.sport, s.idx || 0, s.photo, state.structure);
      const im = new Image(); await new Promise(r => { im.onload = r; im.src = png; });
      const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
      c.getContext('2d').drawImage(im, 0, 0); res.push(c.toDataURL('image/jpeg', 0.92));
    }
    return res;
  }, spec, slides);
  urls.forEach((u, i) => fs.writeFileSync(path.join(out, `${i + 1}.jpg`), Buffer.from(u.split(',')[1], 'base64')));
  console.log(JSON.stringify({ ok: true, files: urls.map((_, i) => path.join(out, `${i + 1}.jpg`)) }));
} finally { await browser.close(); }
