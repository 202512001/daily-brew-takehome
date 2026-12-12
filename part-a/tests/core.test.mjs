import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { getActiveOffer } from '../src/banner.js';
import { calculateSavings, calculateOfferPrice, formatMoney } from '../src/price.js';
import { summarizeReviews } from '../src/reviews.js';
import { escapeHtml, validateProduct } from '../src/validate.js';

const offers = JSON.parse(await readFile(new URL('../data/offers.json', import.meta.url), 'utf8'));
const active = offers[0];
const slug = 'classic-cold-brew';

function contrastRatio(foreground, background) {
  const luminance = (hex) => {
    const channels = hex.slice(1).match(/.{2}/g).map((part) => parseInt(part, 16) / 255)
      .map((value) => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
  };
  const a = luminance(foreground); const b = luminance(background);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

test('offer interval includes start and excludes end', () => {
  assert.equal(getActiveOffer([active], '2026-12-09T23:59:59+05:30', slug), null);
  assert.equal(getActiveOffer([active], active.startsAt, slug).id, active.id);
  assert.equal(getActiveOffer([active], '2026-12-15T12:00:00+05:30', slug).id, active.id);
  assert.equal(getActiveOffer([active], active.endsAt, slug), null);
  assert.equal(getActiveOffer([active], '2027-01-01T00:00:00+05:30', slug), null);
});

test('invalid dates are skipped and higher priority wins', () => {
  const bad = { ...active, id:'bad', startsAt:'no date' };
  const high = { ...active, id:'high', priority:99 };
  assert.equal(getActiveOffer([bad, active], '2026-12-12T00:00:00+05:30', slug).id, active.id);
  assert.equal(getActiveOffer([active, high], '2026-12-12T00:00:00+05:30', slug).id, 'high');
});

test('offer respects product applicability', () => {
  assert.equal(getActiveOffer([active], '2026-12-12T00:00:00+05:30', 'hazelnut-cold-brew').id, active.id);
  assert.equal(getActiveOffer([{ ...active, appliesTo:[slug] }], '2026-12-12T00:00:00+05:30', 'hazelnut-cold-brew'), null);
});

test('savings and formatted rupee amounts are calculated', () => {
  assert.deepEqual(calculateSavings({ current:540, mrp:600 }), { amount:60, percent:10 });
  assert.equal(formatMoney(540), '₹540');
  assert.equal(calculateOfferPrice({ current:540 }, { type:'percent', percentOff:15 }), 459);
  assert.equal(calculateOfferPrice({ current:540 }, { type:'buy-x-get-y', buyQuantity:2, freeQuantity:1 }), 360);
});

test('review average and distribution use all reviews', () => {
  assert.deepEqual(summarizeReviews([{rating:5},{rating:4},{rating:4}]), { average:13/3, count:3, distribution:{1:0,2:0,3:0,4:2,5:1} });
});

test('both product JSON files meet content requirements', async () => {
  const directory = fileURLToPath(new URL('../data/products/', import.meta.url));
  const files = (await readdir(directory)).filter((file) => file.endsWith('.json'));
  assert.ok(files.length >= 2, 'the example products must remain present; new data-only products are allowed');
  const validatedSlugs = new Set();
  for (const file of files) {
    const product = JSON.parse(await readFile(new URL(`../data/products/${file}`, import.meta.url), 'utf8'));
    assert.deepEqual(validateProduct(product), [], file);
    validatedSlugs.add(product.slug);
    assert.equal(product.benefits.length, 3);
    assert.equal(product.faqs.length, 4);
    assert.equal(product.reviews.length, 6);
    for (const background of [product.theme.page, product.theme.nude, product.theme.sand]) {
      assert.ok(contrastRatio(product.theme.deep, background) >= 4.5, `${file}: deep text on ${background}`);
      assert.ok(contrastRatio(product.theme.muted, background) >= 4.5, `${file}: muted text on ${background}`);
      assert.ok(contrastRatio(product.theme.accent, background) >= 4.5, `${file}: accent text on ${background}`);
    }
    assert.ok(contrastRatio(product.theme.page, product.theme.deep) >= 4.5, `${file}: page text on deep brown`);
    assert.ok(contrastRatio(product.theme.page, product.theme.accent) >= 4.5, `${file}: page text on accent`);
  }
  assert.ok(validatedSlugs.has('classic-cold-brew'));
  assert.ok(validatedSlugs.has('hazelnut-cold-brew'));
});

test('HTML encoding covers markup and quote characters', () => {
  assert.equal(escapeHtml(`<img src=x onerror='x'>&`), '&lt;img src=x onerror=&#39;x&#39;&gt;&amp;');
});
