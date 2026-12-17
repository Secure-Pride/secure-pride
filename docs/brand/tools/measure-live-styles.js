/* Measure the rendered styles of the live public site.
 *
 * Read-only: it opens public pages and reads computed styles. It writes
 * nothing, stores nothing, and sends nothing except the page loads.
 *
 * Shape: a Playwright function `async ({ page }) => result`, the form that
 * Cloudflare Browser Rendering's "Dynamic Script" endpoint runs
 * (POST /accounts/{account_id}/browser-rendering/script with
 * { library: "playwright", code: <this file's function> }).
 *
 * The file is deliberately one bare function expression, not a module, so it
 * can be sent as `code` unchanged. That is why linters report the top-level
 * expression as having no effect. To run it under a local Playwright:
 *   const measure = (0, eval)(fs.readFileSync(path, 'utf8'));
 *   const result = await measure({ page });
 *
 * Used for docs/brand/design-system.md v1.0.0 (2026-12-16, DECISION-022).
 */
async ({ page }) => {
  const ORIGIN = 'https://securepride.org';
  const ROUTES = ['/', '/tools/', '/stakes/', '/founder/', '/contact/',
    '/threat-model/', '/tools/scanner/', '/security/', '/privacy/'];
  const results = {};
  await page.setViewportSize({ width: 1280, height: 900 });
  for (const route of ROUTES) {
    await page.goto(ORIGIN + route, { waitUntil: 'networkidle' });
    await page.evaluate(() => document.fonts.ready);
    results[route] = await page.evaluate(() => {
      /** Computed style summary for one element, or null when absent. */
      const describe = (element) => {
        if (!element) return null;
        const s = getComputedStyle(element);
        return {
          className: String(element.className).slice(0, 60),
          color: s.color, background: s.backgroundColor,
          font: s.fontFamily.split(',')[0], size: s.fontSize, weight: s.fontWeight,
          lineHeight: s.lineHeight, tracking: s.letterSpacing, transform: s.textTransform,
          radius: s.borderRadius, borderBottom: `${s.borderBottomWidth} ${s.borderBottomStyle} ${s.borderBottomColor}`,
          padding: s.padding, textStroke: s.webkitTextStroke,
        };
      };
      /** Resolve a custom property to a used color by probing a child element. */
      const resolveColor = (root, property) => {
        const probe = document.createElement('span');
        probe.style.color = `var(${property})`;
        root.appendChild(probe);
        const value = getComputedStyle(probe).color;
        probe.remove();
        return value;
      };
      const one = (selector) => document.querySelector(selector);
      const gemRoot = one('[data-gem]') || document.body;
      return {
        title: document.title,
        gem: gemRoot.getAttribute('data-gem'),
        gemColors: ['--gem', '--gem-on-light', '--gem-on-dark'].map((p) => [p, resolveColor(gemRoot, p)]),
        elements: {
          body: describe(document.body), main: describe(one('main')), footer: describe(one('footer')),
          h1: describe(one('h1')), h2: describe(one('h2')), h3: describe(one('h3')),
          navLink: describe(one('header nav a:not(.site-header__home)')),
          runningHead: describe(one('.running-head')), pageWord: describe(one('.page-word')),
          cellLabel: describe(one('.cell__label')), th: describe(one('th')), td: describe(one('td')),
          grade: describe(one('.grade')), button: describe(one('.k-button')),
        },
        buttonVariants: [...new Set([...document.querySelectorAll('.k-button')].map((b) => b.className))],
        fontsLoaded: [...new Set([...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family))],
        stylesheets: [...document.styleSheets].map((s) => s.href).filter(Boolean),
      };
    });
  }
  return results;
}
