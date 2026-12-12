import { validateProduct } from './validate.js';
import { calculateSavings, calculateOfferPrice, formatMoney } from './price.js';
import { summarizeReviews } from './reviews.js';
import { getActiveOffer, renderBanner } from './banner.js';

const knownProducts = [
  { slug: 'classic-cold-brew', label: 'Classic' },
  { slug: 'hazelnut-cold-brew', label: 'Hazelnut' }
];
const params = new URLSearchParams(location.search);
const requestedSlug = params.get('product') || 'classic-cold-brew';
const simulatedNow = params.get('now');
const root = document.querySelector('#product-root');
const offerRoot = document.querySelector('#offer-region');
const svgNamespace = 'http://www.w3.org/2000/svg';

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function svgNode(tag, attributes = {}, text) {
  const node = document.createElementNS(svgNamespace, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function wrapLabel(text, maxLength = 22) {
  const lines = [];
  let line = '';
  for (const word of text.split(/\s+/)) {
    if (line && `${line} ${word}`.length > maxLength) { lines.push(line); line = word; }
    else line = line ? `${line} ${word}` : word;
  }
  if (line) lines.push(line);
  return lines.slice(0, 4);
}

function makeBottleSvg(slide, product, index) {
  const id = `${product.slug}-${index}`;
  const svg = svgNode('svg', { viewBox: '0 0 520 520', width: '520', height: '520', role: 'img', 'aria-label': slide.description, focusable: 'false' });
  svg.append(svgNode('title', {}, slide.description));
  const defs = svgNode('defs');
  const liquid = svgNode('linearGradient', { id: `${id}-liquid`, x1: '0', y1: '0', x2: '1', y2: '1' });
  liquid.append(svgNode('stop', { offset: '0%', 'stop-color': product.theme.accent }), svgNode('stop', { offset: '100%', 'stop-color': product.theme.deep }));
  const glass = svgNode('linearGradient', { id: `${id}-glass`, x1: '0', y1: '0', x2: '1', y2: '0' });
  glass.append(svgNode('stop', { offset: '0%', 'stop-color': '#fffdf9', 'stop-opacity': '.72' }), svgNode('stop', { offset: '48%', 'stop-color': '#fffdf9', 'stop-opacity': '.22' }), svgNode('stop', { offset: '100%', 'stop-color': product.theme.nude, 'stop-opacity': '.62' }));
  const shadow = svgNode('filter', { id: `${id}-shadow`, x: '-30%', y: '-30%', width: '160%', height: '170%' });
  shadow.append(svgNode('feGaussianBlur', { in: 'SourceAlpha', stdDeviation: '12', result: 'blur' }), svgNode('feOffset', { dy: '12', result: 'offset' }), svgNode('feColorMatrix', { in: 'offset', type: 'matrix', values: '0 0 0 0 .24 0 0 0 0 .15 0 0 0 0 .10 0 0 0 .2 0', result: 'shadow' }), svgNode('feBlend', { in: 'SourceGraphic', in2: 'shadow', mode: 'normal' }));
  const grain = svgNode('filter', { id: `${id}-grain`, x: '0', y: '0', width: '100%', height: '100%' });
  const grainAlpha = svgNode('feComponentTransfer', { in: 'mono' });
  grainAlpha.append(svgNode('feFuncA', { type: 'table', tableValues: '0 .1' }));
  grain.append(svgNode('feTurbulence', { type: 'fractalNoise', baseFrequency: '.82', numOctaves: '2', seed: '8', stitchTiles: 'stitch', result: 'noise' }), svgNode('feColorMatrix', { in: 'noise', type: 'saturate', values: '0', result: 'mono' }), grainAlpha);
  defs.append(liquid, glass, shadow, grain);
  const clip = svgNode('clipPath', { id: `${id}-bottle` });
  clip.append(svgNode('path', { d: 'M216 88h88v59c0 13 27 22 51 39 18 13 26 28 26 51v231q0 30-30 30H169q-30 0-30-30V237c0-23 8-38 26-51 24-17 51-26 51-39z' }));
  defs.append(clip); svg.append(defs);

  svg.append(svgNode('rect', { width: '520', height: '560', rx: '36', fill: product.theme.nude }));
  svg.append(svgNode('circle', { cx: '91', cy: '104', r: '57', fill: product.theme.page, opacity: '.7' }), svgNode('circle', { cx: '430', cy: '412', r: '91', fill: product.theme.sand, opacity: '.7' }));
  svg.append(svgNode('ellipse', { cx: '260', cy: '501', rx: '123', ry: '20', fill: product.theme.deep, opacity: '.14', filter: `url(#${id}-shadow)` }));
  const bottleArt = svgNode('g', { transform: 'translate(-34 -54) scale(1.13)' });
  bottleArt.append(svgNode('path', { d: 'M216 88h88v59c0 13 27 22 51 39 18 13 26 28 26 51v231q0 30-30 30H169q-30 0-30-30V237c0-23 8-38 26-51 24-17 51-26 51-39z', fill: `url(#${id}-glass)`, stroke: product.theme.deep, 'stroke-width': '4', filter: `url(#${id}-shadow)` }));
  bottleArt.append(svgNode('rect', { x: '211', y: '65', width: '98', height: '31', rx: '10', fill: product.theme.deep }), svgNode('path', { d: 'M151 205h218v250q0 24-24 24H175q-24 0-24-24z', fill: `url(#${id}-liquid)`, 'clip-path': `url(#${id}-bottle)`, opacity: '.96' }));
  bottleArt.append(svgNode('path', { d: 'M164 225c5-22 28-34 47-44M356 214c10 9 15 21 17 36', fill: 'none', stroke: '#fffdf9', 'stroke-width': '12', 'stroke-linecap': 'round', opacity: '.72' }));
  bottleArt.append(svgNode('path', { d: 'M189 245v176', fill: 'none', stroke: '#fffdf9', 'stroke-width': '8', 'stroke-linecap': 'round', opacity: '.5' }));
  const label = svgNode('g', { class: 'bottle-label' });
  label.append(svgNode('rect', { x: '169', y: '274', width: '182', height: '135', rx: '8', fill: product.theme.page, stroke: product.theme.sand, 'stroke-width': '3' }));
  label.append(svgNode('text', { x: '260', y: '297', 'text-anchor': 'middle', class: 'bottle-brand' }, 'DAILY BREW'));
  const nameLines = wrapLabel(product.name);
  const name = svgNode('text', { x: '260', y: '326', 'text-anchor': 'middle', class: 'bottle-name' });
  nameLines.forEach((line, lineIndex) => name.append(svgNode('tspan', { x: '260', dy: lineIndex ? '17' : '0' }, line)));
  label.append(name, svgNode('text', { x: '260', y: '392', 'text-anchor': 'middle', class: 'bottle-volume' }, `SLOW STEEPED · ${product.bottleLabel.toUpperCase()}`));
  bottleArt.append(label);
  for (const [x, y, radius] of [[178, 218, 4], [343, 202, 5], [364, 294, 3], [156, 344, 4], [350, 430, 3], [190, 453, 5]]) {
    bottleArt.append(svgNode('circle', { cx: x, cy: y, r: radius, class: 'condensation', fill: '#fffdf9', opacity: '.82' }));
  }
  bottleArt.append(svgNode('circle', { cx: '410', cy: '170', r: '6', class: 'brew-bubble bubble-one', fill: product.theme.page }), svgNode('circle', { cx: '426', cy: '197', r: '4', class: 'brew-bubble bubble-two', fill: product.theme.page }), svgNode('circle', { cx: '397', cy: '217', r: '3', class: 'brew-bubble bubble-three', fill: product.theme.page }));
  svg.append(bottleArt);
  svg.append(svgNode('rect', { width: '520', height: '560', rx: '36', fill: '#fff', opacity: '.11', filter: `url(#${id}-grain)`, 'pointer-events': 'none' }));
  return svg;
}

function makeDetailSvg(kind, product, title) {
  const svg = svgNode('svg', { viewBox: '0 0 520 500', width: '520', height: '500', role: 'img', 'aria-label': title, focusable: 'false' });
  svg.append(svgNode('title', {}, title), svgNode('rect', { width: '520', height: '500', rx: '32', fill: product.theme.nude }));
  if (kind === 'beans') {
    for (const [x, y, rotate] of [[161, 155, -28], [229, 119, 28], [298, 190, -20], [201, 235, 32], [353, 127, 35]]) {
      svg.append(svgNode('ellipse', { cx: x, cy: y, rx: '42', ry: '24', fill: product.theme.accent, transform: `rotate(${rotate} ${x} ${y})` }));
      svg.append(svgNode('path', { d: `M${x-22} ${y+9}q22-18 44-30`, stroke: product.theme.nude, 'stroke-width': '4', fill: 'none', opacity: '.8' }));
    }
    svg.append(svgNode('text', { x: '260', y: '430', 'text-anchor': 'middle', class: 'detail-title' }, 'A slow, patient steep'));
  } else {
    svg.append(svgNode('path', { d: 'M180 92h160l-22 198H202z', fill: product.theme.page, stroke: product.theme.deep, 'stroke-width': '5', 'stroke-linejoin': 'round' }), svgNode('path', { d: 'M194 185h132l-10 92H205z', fill: product.theme.accent, opacity: '.88' }), svgNode('path', { d: 'M308 57l-47 127', stroke: '#fffdf9', 'stroke-width': '13', 'stroke-linecap': 'round' }), svgNode('rect', { x: '215', y: '159', width: '33', height: '27', rx: '7', fill: product.theme.page, opacity: '.9' }), svgNode('rect', { x: '277', y: '211', width: '34', height: '25', rx: '6', fill: product.theme.page, opacity: '.85' }), svgNode('text', { x: '260', y: '430', 'text-anchor': 'middle', class: 'detail-title' }, 'Pour gently. Sip slowly.'));
  }
  return svg;
}

function makeGallerySlide(slide, index, product) {
  const item = element('div', 'gallery-slide'); item.id = `slide-${index + 1}`;
  item.append(index === 0 ? makeBottleSvg(slide, product, index) : makeDetailSvg(slide.kind, product, slide.description));
  item.append(element('p', 'gallery-caption', slide.title));
  return item;
}

function makeBenefitIcon(index, accent) {
  const svg = svgNode('svg', { viewBox: '0 0 48 48', 'aria-hidden': 'true', focusable: 'false' });
  const line = { fill: 'none', stroke: accent, 'stroke-width': '1.8', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' };
  if (index === 0) svg.append(svgNode('path', { d: 'M12 29c0-9 9-18 21-18 2 12-7 25-17 25-3 0-4-3-4-7Z', ...line }), svgNode('path', { d: 'M14 36c6-9 11-14 18-20', ...line }));
  else if (index === 1) svg.append(svgNode('path', { d: 'M18 8h12v8c0 2 7 5 7 11v11H11V27c0-6 7-9 7-11z', ...line }), svgNode('path', { d: 'M14 28h20M20 8v6m8-6v6', ...line }));
  else svg.append(svgNode('path', { d: 'M24 7v5m0 24v5M7 24h5m24 0h5M12 12l4 4m16 16 4 4m0-24-4 4m-16 16-4 4', ...line }), svgNode('circle', { cx: '24', cy: '24', r: '9', ...line }));
  return svg;
}

function makeMarquee(phrases) {
  const section = element('section', 'marquee-band');
  section.setAttribute('aria-label', phrases.join(' · '));
  const viewport = element('div', 'marquee-viewport'); const track = element('div', 'marquee-track');
  for (let copy = 0; copy < 2; copy += 1) {
    const group = element('div', 'marquee-copy');
    if (copy) group.setAttribute('aria-hidden', 'true');
    phrases.forEach((phrase) => { group.append(element('span', 'marquee-phrase', phrase), element('span', 'marquee-dot', '✳')); });
    track.append(group);
  }
  viewport.append(track); section.append(viewport); return section;
}

function renderReviews(reviews, target, theme) {
  const summary = summarizeReviews(reviews);
  const header = element('div', 'review-overview');
  const rating = element('div', 'review-rating');
  rating.append(element('span', 'review-average', summary.average.toFixed(1)), element('span', 'stars', '★★★★★'), element('span', 'review-count', `${summary.count} sample reviews`));
  const distribution = element('ul', 'rating-distribution');
  for (let stars = 5; stars >= 1; stars -= 1) {
    const row = element('li', 'rating-row'); row.append(element('span', 'rating-label', `${stars} stars`));
    const track = element('span', 'rating-track'); const fill = element('span', 'rating-fill');
    fill.style.width = `${summary.count ? summary.distribution[stars] / summary.count * 100 : 0}%`;
    track.append(fill); row.append(track); row.append(element('span', 'rating-count', String(summary.distribution[stars]))); distribution.append(row);
  }
  header.append(rating, distribution); target.append(header);
  const list = element('div', 'review-list');
  for (const review of reviews) {
    const card = element('article', 'review-card');
    const top = element('div', 'review-meta'); top.append(element('span', 'stars', `${'★'.repeat(review.rating)}${'☆'.repeat(5 - review.rating)}`));
    const date = element('time', 'review-date', review.date); date.dateTime = review.date; top.append(date); card.append(top);
    card.append(element('h3', 'review-title', review.title), element('p', 'review-copy', review.text));
    const author = element('div', 'review-author');
    const initials = review.name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase();
    const avatar = element('span', 'review-avatar', initials); avatar.style.backgroundColor = theme.accent; avatar.style.color = theme.page;
    author.append(avatar, element('span', '', review.name));
    if (review.verified === true) author.append(element('span', 'verified-badge', 'Verified'));
    card.append(author); list.append(card);
  }
  target.append(list);
}

function renderStructuredData(product, reviewSummary, offers, now) {
  const offer = getActiveOffer(offers, now, product.slug);
  const data = {
    '@context': 'https://schema.org', '@type': 'Product', name: product.name,
    description: product.shortDescription, sku: product.slug,
    offers: { '@type': 'Offer', priceCurrency: product.price.currency, price: product.price.current, availability: 'https://schema.org/InStock' },
    aggregateRating: { '@type': 'AggregateRating', ratingValue: reviewSummary.average.toFixed(1), reviewCount: reviewSummary.count }
  };
  if (offer) data.offers.description = offer.message;
  const script = element('script'); script.type = 'application/ld+json'; script.textContent = JSON.stringify(data).replace(/</g, '\\u003c');
  document.head.querySelector('#product-jsonld')?.remove(); script.id = 'product-jsonld'; document.head.append(script);
}

function renderSwitcher(activeSlug, product) {
  const nav = document.querySelector('#product-switcher');
  nav.replaceChildren();
  const choices = [...knownProducts];
  if (!choices.some((choice) => choice.slug === activeSlug)) choices.push({ slug: activeSlug, label: product.name });
  for (const choice of choices) {
    const link = element('a', choice.slug === activeSlug ? 'switch-link is-current' : 'switch-link', choice.label);
    link.href = `?product=${encodeURIComponent(choice.slug)}`;
    if (choice.slug === activeSlug) link.setAttribute('aria-current', 'page');
    nav.append(link);
  }
}

function makeQuantityControl(onChange) {
  const control = element('div', 'quantity-control');
  const minus = element('button', 'quantity-step', '−'); minus.type = 'button'; minus.setAttribute('aria-label', 'Decrease quantity');
  const value = element('output', 'quantity-value', '1'); value.setAttribute('aria-live', 'polite');
  const plus = element('button', 'quantity-step', '+'); plus.type = 'button'; plus.setAttribute('aria-label', 'Increase quantity');
  control.append(minus, value, plus);
  minus.addEventListener('click', () => onChange(-1)); plus.addEventListener('click', () => onChange(1));
  return { control, value };
}

function addRevealEnhancement(container) {
  if (!('IntersectionObserver' in window) || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const targets = [...container.querySelectorAll('.reveal-item')];
  if (!targets.length) return;
  document.body.classList.add('reveal-enhanced');
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (entry.isIntersecting) { entry.target.classList.add('is-visible'); observer.unobserve(entry.target); }
    }
  }, { threshold: 0.08 });
  targets.forEach((target) => observer.observe(target));
}

function renderPage(product, offers) {
  const { theme } = product;
  const style = document.documentElement.style;
  for (const key of ['page', 'nude', 'sand', 'accent', 'deep', 'muted']) style.setProperty(`--${key}`, theme[key]);
  document.title = product.seo.title;
  let description = document.head.querySelector('meta[name="description"]');
  if (!description) { description = element('meta'); description.name = 'description'; document.head.append(description); }
  description.content = product.seo.description;

  const now = simulatedNow ? new Date(simulatedNow) : new Date();
  const activeOffer = getActiveOffer(offers, now, product.slug);
  const savings = calculateSavings(product.price);
  const summary = summarizeReviews(product.reviews);
  const gallery = element('section', 'product-gallery'); gallery.setAttribute('aria-label', `${product.name} gallery`);
  const slides = element('div', 'gallery-track');
  product.gallery.forEach((slide, index) => slides.append(makeGallerySlide(slide, index, product)));
  const dots = element('nav', 'gallery-dots'); dots.setAttribute('aria-label', 'Product images');
  product.gallery.forEach((_, index) => {
    const link = element('a', 'gallery-dot', String(index + 1)); link.href = `#slide-${index + 1}`;
    link.setAttribute('aria-label', `Show image ${index + 1}`); dots.append(link);
  });
  gallery.append(slides, dots);

  const intro = element('section', 'product-intro');
  intro.append(element('p', 'eyebrow', 'DAILY BREW BY GUTBASKET'), element('h1', '', product.name), element('p', 'subtitle', product.subtitle), element('p', 'short-description', product.shortDescription), element('p', 'first-benefit', product.benefits[0]));
  const ratingLine = element('p', 'rating-line'); ratingLine.setAttribute('aria-label', `${summary.average.toFixed(1)} out of 5 from ${summary.count} sample reviews`);
  ratingLine.append(element('span', 'stars', '★★★★★'), element('span', '', `${summary.average.toFixed(1)} · ${summary.count} reviews`)); intro.append(ratingLine);

  const price = element('section', 'price-block'); price.setAttribute('aria-label', 'Price and purchase');
  const priceTop = element('div', 'price-top');
  priceTop.append(element('p', 'price-current', formatMoney(product.price.current, product.price.currency)), element('p', 'price-mrp', `MRP ${formatMoney(product.price.mrp, product.price.currency)}`));
  priceTop.append(element('span', 'savings-pill', `${savings.percent}% off · save ${formatMoney(savings.amount, product.price.currency)}`));
  price.append(priceTop);
  const effective = calculateOfferPrice(product.price, activeOffer);
  if (effective !== null && activeOffer?.type === 'percent') price.append(element('p', 'offer-price', `With ${activeOffer.code || 'this offer'}: ${formatMoney(effective, product.price.currency)} per ${product.purchaseUnit}`));
  if (effective !== null && activeOffer?.type === 'buy-x-get-y') price.append(element('p', 'offer-price', `Buy ${activeOffer.buyQuantity}, get ${activeOffer.freeQuantity} free: ${formatMoney(effective, product.price.currency)} per ${product.purchaseUnit} when you buy ${activeOffer.buyQuantity + activeOffer.freeQuantity}`));
  let quantity = 1;
  const quantityViews = [];
  const updateQuantity = (change) => { quantity = Math.max(1, Math.min(99, quantity + change)); quantityViews.forEach((output) => { output.value = String(quantity); output.textContent = String(quantity); }); };
  const desktopQuantity = makeQuantityControl(updateQuantity); quantityViews.push(desktopQuantity.value);
  const desktopPurchase = element('div', 'purchase-row'); desktopPurchase.append(desktopQuantity.control);
  const buyDemo = element('button', 'add-button', 'Add to cart · demo'); buyDemo.type = 'button';
  buyDemo.addEventListener('click', () => { buyDemo.textContent = 'Demo only · no cart connected'; }); desktopPurchase.append(buyDemo); price.append(desktopPurchase);

  const benefits = element('section', 'content-section benefits-section reveal-item');
  benefits.append(element('p', 'section-kicker', 'THE DAILY RITUAL'), element('h2', '', 'A little better, by design.'));
  const benefitList = element('ol', 'benefit-grid');
  product.benefits.forEach((benefit, index) => {
    const card = element('li', 'benefit-card'); card.append(makeBenefitIcon(index, theme.accent));
    card.append(element('span', 'benefit-number', `0${index + 1}`), element('h3', '', benefit)); benefitList.append(card);
  });
  benefits.append(benefitList);

  const ingredients = element('section', 'content-section ingredients-section reveal-item');
  ingredients.append(element('p', 'section-kicker', 'SIMPLE, THOUGHTFUL INGREDIENTS'), element('h2', '', 'Nothing to hide.'), element('p', 'section-copy', product.ingredients));
  const marquee = makeMarquee(product.brandPhrases);

  const serving = element('section', 'content-section serving-section reveal-item');
  serving.append(element('p', 'section-kicker', 'MAKE IT YOUR MOMENT'), element('h2', '', 'How to serve'));
  const timeline = element('ol', 'serve-timeline');
  product.howToServe.forEach((step, index) => { const item = element('li', 'serve-step'); item.append(element('span', 'serve-number', `0${index + 1}`), element('p', '', step)); timeline.append(item); });
  serving.append(timeline, element('p', 'storage-note', product.storageNote));

  const faq = element('section', 'content-section faq-section reveal-item');
  faq.append(element('p', 'section-kicker', 'GOOD TO KNOW'), element('h2', '', 'A few good questions'));
  const faqList = element('div', 'faq-list');
  product.faqs.forEach((item) => {
    const details = element('details', 'faq-item'); const question = element('summary', '', item.question);
    const answer = element('div', 'faq-answer'); answer.append(element('p', '', item.answer)); details.append(question, answer); faqList.append(details);
  });
  faq.append(faqList);

  const reviewsSection = element('section', 'content-section reviews-section reveal-item');
  reviewsSection.append(element('p', 'section-kicker', 'KIND WORDS, REAL PEOPLE'), element('h2', '', 'The good word.'));
  renderReviews(product.reviews, reviewsSection, theme);

  const container = element('div', 'product-layout'); const hero = element('section', 'product-hero');
  const heroVisual = element('div', 'hero-visual'); heroVisual.append(gallery);
  const purchasePanel = element('div', 'purchase-panel'); purchasePanel.append(intro, price);
  hero.append(heroVisual, purchasePanel);
  container.append(hero, benefits, marquee, ingredients, serving, faq, reviewsSection);

  const sticky = element('div', 'sticky-buy');
  const stickyPrice = element('div', 'sticky-price'); stickyPrice.append(element('span', 'sticky-caption', product.purchaseLabel), element('span', 'sticky-amount', formatMoney(product.price.current, product.price.currency)));
  const stickyQuantity = makeQuantityControl(updateQuantity); quantityViews.push(stickyQuantity.value);
  const stickyButton = element('button', 'sticky-add', 'Add to cart · demo'); stickyButton.type = 'button'; stickyButton.addEventListener('click', () => { stickyButton.textContent = 'Demo only'; });
  sticky.append(stickyPrice, stickyQuantity.control, stickyButton); container.append(sticky);
  root.replaceChildren(container);
  renderStructuredData(product, summary, offers, now);
  renderSwitcher(product.slug, product);
  renderBanner(offers, product.slug, offerRoot, simulatedNow ? new Date(simulatedNow) : null);
  addRevealEnhancement(container);
}

async function start() {
  if (location.protocol === 'file:') {
    root.replaceChildren(element('div', 'error-card', 'To load product content, serve this folder over HTTP. From part-a run `python3 -m http.server`, then open http://localhost:8000.'));
    return;
  }
  if (!/^[a-z0-9-]+$/.test(requestedSlug)) {
    root.replaceChildren(element('div', 'error-card', 'We could not find that product. Choose a product above.'));
    renderSwitcher('', { name: 'Products' }); return;
  }
  if (simulatedNow) { const chip = document.querySelector('#preview-chip'); chip.hidden = false; chip.textContent = `Preview mode: simulated date · ${simulatedNow}`; }
  try {
    const [productResponse, offersResponse] = await Promise.all([
      fetch(`./data/products/${encodeURIComponent(requestedSlug)}.json`), fetch('./data/offers.json')
    ]);
    if (!productResponse.ok) throw new Error(productResponse.status === 404 ? 'Unknown product.' : `Product file returned ${productResponse.status}.`);
    if (!offersResponse.ok) throw new Error(`Offer config returned ${offersResponse.status}.`);
    const [product, offers] = await Promise.all([productResponse.json(), offersResponse.json()]);
    const errors = validateProduct(product);
    if (product.slug !== requestedSlug) errors.push('Product slug must match its file name.');
    if (errors.length) throw new Error(errors.join(' '));
    if (!Array.isArray(offers)) throw new Error('Offer config must contain a list.');
    renderPage(product, offers);
  } catch (error) {
    root.replaceChildren(element('div', 'error-card', `This product could not be loaded. Check that its JSON is valid and try again. (${error.message})`));
    console.error('Product rendering failed:', error);
  }
}

start();
