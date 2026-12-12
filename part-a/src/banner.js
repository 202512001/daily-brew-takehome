const MAX_TIMEOUT = 2_147_000_000;

export function getActiveOffer(offers, now, productSlug) {
  const time = now instanceof Date ? now.getTime() : new Date(now).getTime();
  const valid = [];
  for (const offer of offers) {
    const start = Date.parse(offer.startsAt);
    const end = Date.parse(offer.endsAt);
    if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) {
      console.warn(`Offer ${offer.id || '(unknown)'} has invalid dates and was skipped.`);
      continue;
    }
    if (!Array.isArray(offer.appliesTo) || !(offer.appliesTo.includes('all') || offer.appliesTo.includes(productSlug))) continue;
    if (start <= time && time < end) valid.push({ ...offer, _start: start, _end: end });
  }
  valid.sort((a, b) => (b.priority || 0) - (a.priority || 0));
  return valid[0] || null;
}

function readDismissed(id) {
  try { return localStorage.getItem(`dailybrew-dismissed-${id}`) === 'yes'; } catch { return false; }
}

function markDismissed(id) {
  try { localStorage.setItem(`dailybrew-dismissed-${id}`, 'yes'); } catch { /* Private browsing may disable storage. */ }
}

function scheduleNextBoundary(offers, now, onChange) {
  const current = now.getTime();
  const boundaries = offers.flatMap((offer) => [Date.parse(offer.startsAt), Date.parse(offer.endsAt)])
    .filter((stamp) => Number.isFinite(stamp) && stamp > current);
  if (!boundaries.length) return;
  const delay = Math.min(Math.min(...boundaries) - current + 20, MAX_TIMEOUT);
  window.setTimeout(onChange, Math.max(20, delay));
}

function countdownText(endsAt, now) {
  const remaining = Date.parse(endsAt) - now.getTime();
  if (remaining <= 0 || remaining >= 48 * 60 * 60 * 1000) return '';
  const hours = Math.floor(remaining / 3_600_000);
  const minutes = Math.floor((remaining % 3_600_000) / 60_000);
  return `Ends in ${hours}h ${minutes}m`;
}

export function renderBanner(offers, productSlug, root, simulatedNow = null) {
  const now = simulatedNow ? new Date(simulatedNow) : new Date();
  root.replaceChildren();
  const offer = getActiveOffer(offers, now, productSlug);
  if (!offer || readDismissed(offer.id)) {
    if (!simulatedNow) scheduleNextBoundary(offers, now, () => renderBanner(offers, productSlug, root));
    return;
  }
  const banner = document.createElement('div');
  banner.className = 'offer-banner';
  const message = document.createElement('span');
  message.textContent = offer.message;
  banner.append(message);
  const timer = countdownText(offer.endsAt, now);
  if (timer) {
    const countdown = document.createElement('span');
    countdown.className = 'offer-countdown';
    countdown.textContent = timer;
    banner.append(countdown);
  }
  if (offer.code) {
    const code = document.createElement('strong');
    code.className = 'offer-code';
    code.textContent = offer.code;
    banner.append(code);
    const copy = document.createElement('button');
    copy.type = 'button'; copy.className = 'offer-action'; copy.textContent = 'Copy'; copy.setAttribute('aria-label', 'Copy offer code'); copy.setAttribute('aria-live', 'polite');
    copy.addEventListener('click', async () => {
      try {
        if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(offer.code);
        else { const field = document.createElement('textarea'); field.value = offer.code; document.body.append(field); field.select(); const copied = document.execCommand('copy'); field.remove(); if (!copied) throw new Error('Clipboard unavailable'); }
        copy.textContent = 'Copied!';
      } catch { copy.textContent = `Code: ${offer.code}`; }
    });
    banner.append(copy);
  }
  const dismiss = document.createElement('button');
  dismiss.type = 'button'; dismiss.className = 'offer-action'; dismiss.setAttribute('aria-label', 'Dismiss offer'); dismiss.textContent = '×';
  dismiss.addEventListener('click', () => { markDismissed(offer.id); root.replaceChildren(); });
  banner.append(dismiss);
  root.append(banner);
  if (!simulatedNow) scheduleNextBoundary(offers, now, () => renderBanner(offers, productSlug, root));
}
