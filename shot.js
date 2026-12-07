const { chromium } = require('playwright-core');
(async () => {
  const exe = '/home/hatch/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome';
  const dir = '/home/hatch/workspace/maktabah-al-irshad';
  const browser = await chromium.launch({ executablePath: exe, headless: true,
    args: ['--no-sandbox', '--disable-gpu', '--force-device-scale-factor=1', '--hide-scrollbars'] });
  const page = await browser.newPage({ viewport: { width: 720, height: 1280 } });
  await page.goto('file://' + dir + '/splash.html');
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(1500);
  await page.screenshot({ path: dir + '/splash-preview.png' });
  console.log('saved splash-preview.png');
  await browser.close();
  console.log('DONE');
})();
