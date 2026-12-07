const { chromium } = require('playwright-core');

const EXPECTED = [
  ['سوانح حیات', 'sawanih-hayat.html'],
  ['آڈیو بیانات', 'audio-bayanat.html'],
  ['ویڈیو بیانات', 'video-bayanat.html'],
  ['کتب', 'kutub.html'],
  ['مضامین', 'mazameen.html'],
  ['تاثرات', 'tassurat.html'],
];

(async () => {
  const exe = '/home/hatch/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome';
  const dir = '/home/hatch/workspace/maktabah-al-irshad';
  const browser = await chromium.launch({ executablePath: exe, headless: true,
    args: ['--no-sandbox', '--disable-gpu', '--force-device-scale-factor=1', '--hide-scrollbars'] });

  const results = [];
  const seenUrls = new Set();

  // --- Test at 720x1280 (design viewport) ---
  const page = await browser.newPage({ viewport: { width: 720, height: 1280 } });
  page.on('pageerror', e => console.log('PAGE ERROR:', e.message));
  await page.goto('file://' + dir + '/home.html');
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(800);

  for (let i = 0; i < EXPECTED.length; i++) {
    const [title, file] = EXPECTED[i];
    const r = { card: title, expect: file };
    try {
      await page.goto('file://' + dir + '/home.html');
      await page.waitForTimeout(400);
      await page.locator('.cards .card').nth(i).click();
      await page.waitForTimeout(600);
      r.url = page.url().split('/').pop();
      r.title = (await page.locator('.page-title').first().textContent() || '').trim();
      r.backBtn = await page.locator('.back').count();
      r.backHref = await page.locator('.back').first().getAttribute('href');
      seenUrls.add(r.url);
      // click back and confirm return to home
      await page.locator('.back').first().click();
      await page.waitForTimeout(600);
      r.backToHome = page.url().endsWith('home.html');
      r.ok = (r.url === file) && (r.title === title) && (r.backBtn === 1) &&
             (r.backHref === '../home.html') && r.backToHome;
    } catch (e) {
      r.ok = false; r.error = e.message.split('\n')[0];
    }
    results.push(r);
    console.log(JSON.stringify(r));
  }

  console.log('DISTINCT_URLS:', seenUrls.size, [...seenUrls].join(','));

  // --- Mobile check at 390x844 (small phone, touch) ---
  const m = await browser.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  await m.goto('file://' + dir + '/home.html');
  await m.evaluate(() => document.fonts.ready);
  await m.waitForTimeout(800);
  const overflow = await m.evaluate(() => ({
    scrollW: document.documentElement.scrollWidth,
    innerW: window.innerWidth,
    hOverflow: document.documentElement.scrollWidth > window.innerWidth + 1
  }));
  console.log('MOBILE_390:', JSON.stringify(overflow));
  // tap first and last card on the small viewport
  for (const idx of [0, 5]) {
    try {
      await m.goto('file://' + dir + '/home.html');
      await m.waitForTimeout(400);
      await m.locator('.cards .card').nth(idx).tap();
      await m.waitForTimeout(600);
      const url = m.url().split('/').pop();
      const backVisible = await m.locator('.back').first().isVisible();
      await m.locator('.back').first().tap();
      await m.waitForTimeout(600);
      console.log('MOBILE_TAP:', JSON.stringify({ idx, url, backVisible, backToHome: m.url().endsWith('home.html') }));
    } catch (e) {
      console.log('MOBILE_TAP_FAIL:', idx, e.message.split('\n')[0]);
    }
  }

  await browser.close();
  const passed = results.filter(r => r.ok).length;
  console.log('SUMMARY: ' + passed + '/' + results.length + ' cards passed at 720px');
  console.log('DONE');
})();
