const {test, expect} = require('@playwright/test');

// The header controls collapse while the search input has focus. Pressing Search blurs the
// input, so the button must still receive both mousedown and mouseup for the click to count.
for (const width of [800, 1280]) {
  for (const reducedMotion of ['reduce', 'no-preference']) {
    test('mouse click on Search right after typing lands on the button at ' + width + 'px with ' + reducedMotion, async ({page}) => {
      await page.setViewportSize({width, height:800});
      await page.emulateMedia({reducedMotion});
      await page.route('**/*', route => {
        const url = new URL(route.request().url());
        if (url.origin !== 'http://127.0.0.1:4173') return route.abort();
        if (url.pathname === '/api/public/records') return route.fulfill({json:[]});
        if (url.pathname === '/api/auth/session') return route.fulfill({json:{user:null, grants:[], capabilities:[], csrfToken:'a'.repeat(64)}});
        if (url.pathname.startsWith('/api/')) return route.fulfill({json:{data:[], count:0, page:{nextCursor:null}}});
        return route.continue();
      });
      await page.goto('/index.html#board-section');
      await page.locator('#searchInput').fill('คลอง');
      await page.waitForTimeout(500); // Let the header finish expanding.
      await page.evaluate(() => {
        window.releasedOn = [];
        for (const type of ['mouseup', 'click']) {
          document.addEventListener(type, event => window.releasedOn.push(type + ':' + Boolean(event.target.closest('.search-btn'))), true);
        }
      });
      // Off-centre on purpose: the collapsed controls sit at the button's leading edge.
      const box = await page.getByRole('button', {name:'ค้นหา', exact:true}).boundingBox();
      for (const part of [.1, .5, .9]) {
        await page.locator('#searchInput').focus();
        await page.waitForTimeout(500);
        await page.mouse.click(box.x + box.width * part, box.y + box.height / 2);
      }
      expect(await page.evaluate(() => window.releasedOn)).toEqual(Array(3).fill(['mouseup:true', 'click:true']).flat());
    });
  }
}
