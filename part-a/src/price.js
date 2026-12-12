export function formatMoney(amount, currency = 'INR') {
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency, maximumFractionDigits: 0 }).format(amount);
}

export function calculateSavings(price) {
  const amount = Math.max(0, price.mrp - price.current);
  return { amount, percent: price.mrp > 0 ? Math.round((amount / price.mrp) * 100) : 0 };
}

export function calculateOfferPrice(price, offer) {
  if (!offer) return null;
  if (offer.type === 'percent' && Number.isFinite(offer.percentOff)) return Math.round(price.current * (1 - offer.percentOff / 100));
  if (offer.type === 'buy-x-get-y' && offer.buyQuantity > 0 && offer.freeQuantity > 0) return Math.round(price.current * offer.buyQuantity / (offer.buyQuantity + offer.freeQuantity));
  return null;
}
