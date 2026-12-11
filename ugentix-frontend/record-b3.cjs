const { chromium } = require('playwright');
const fs = require('fs');
const OUT = '/tmp/parts'; fs.mkdirSync(OUT, { recursive: true });
const CSS = 'position:fixed;left:0;right:0;bottom:0;z-index:2147483647;padding:16px 26px;font:600 23px/1.35 "Segoe UI",system-ui,Arial,sans-serif;color:#fff;background:rgba(11,29,87,.92);box-shadow:0 -2px 12px rgba(0,0,0,.25)';
const cap = (page, text, rtl) => page.evaluate(([t, r, css]) => {
  let el = document.getElementById('__cap');
  if (!el) { el = document.createElement('div'); el.id = '__cap'; el.style.cssText = css; document.body.appendChild(el); }
  el.dir = r ? 'rtl' : 'ltr'; el.style.textAlign = r ? 'right' : 'left'; el.textContent = t;
}, [text, rtl, CSS]);
const t0 = Date.now();
const mark = (n) => console.log(n, ((Date.now() - t0) / 1000).toFixed(2));
(async () => {
  const [token, reportUrl] = process.argv.slice(2);
  const browser = await chromium.launch();
  const open = async () => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir: OUT, size: { width: 1280, height: 720 } } });
    await ctx.addInitScript(([t]) => { localStorage.setItem('ugentix_access_token', t); localStorage.setItem('ugentix_language', 'en'); }, [token]);
    const page = await ctx.newPage(); page.setDefaultTimeout(200000);
    return { ctx, page };
  };
  const done = async (ctx, name) => { const p = await (await ctx.pages())[0].video().path(); await ctx.close(); const to = `${OUT}/${name}.webm`; fs.renameSync(p, to); console.log(name, to); };

  {
    const { ctx, page } = await open();
    await page.goto(reportUrl, { waitUntil: 'networkidle' }); await page.waitForTimeout(2000);
    await cap(page, '4. The report: what was found, and what to fix first'); await page.waitForTimeout(4500);
    await page.mouse.wheel(0, 640); await page.waitForTimeout(2000);
    await page.mouse.wheel(0, 760); await page.waitForTimeout(1200);
    await cap(page, '5. Market research inside the report: a real search, then who the sources talk about');
    const q = page.getByLabel('Your market question');
    await q.scrollIntoViewIfNeeded();
    await q.fill('books to scrape customers reviews needs pricing');
    await page.waitForTimeout(700);
    mark('click');
    await page.getByRole('button', { name: 'Search the market' }).click();
    await page.waitForTimeout(1500);
    await page.waitForFunction(() => /Sources read/i.test(document.body.innerText), { timeout: 190000 });
    mark('found');
    await page.waitForTimeout(1500);
    const card = page.locator('.ux-card').filter({ hasText: /Sources read/i }).first();
    await card.scrollIntoViewIfNeeded();
    await page.waitForTimeout(1500);
    await page.mouse.wheel(0, 420); await page.waitForTimeout(3000);
    await page.mouse.wheel(0, 380); await page.waitForTimeout(3000);
    mark('end');
    await done(ctx, 'b3');
  }
  {
    const { ctx, page } = await open();
    await page.goto('http://localhost:8000/evaluation', { waitUntil: 'networkidle' });
    await page.waitForFunction(() => /detector only/i.test(document.body.innerText), { timeout: 60000 });
    await page.waitForTimeout(1000);
    await page.mouse.wheel(0, 380); await page.waitForTimeout(1500);
    await cap(page, '6. Evaluation: three configurations, the same runs, scored side by side');
    await page.waitForTimeout(6000);
    await done(ctx, 'c3');
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
