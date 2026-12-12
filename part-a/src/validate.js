export function validateProduct(product) {
  const errors = [];
  const required = ['slug', 'name', 'subtitle', 'shortDescription', 'bottleLabel', 'purchaseLabel', 'purchaseUnit', 'theme', 'price', 'gallery', 'benefits', 'brandPhrases', 'ingredients', 'howToServe', 'storageNote', 'faqs', 'reviews', 'seo'];
  if (!product || typeof product !== 'object' || Array.isArray(product)) return ['Product must be an object.'];
  for (const field of required) if (!(field in product)) errors.push(`Missing field: ${field}`);
  if (typeof product.slug !== 'string' || !/^[a-z0-9-]+$/.test(product.slug)) errors.push('slug must contain lowercase letters, numbers, and hyphens.');
  if (!product.price || !Number.isFinite(product.price.current) || !Number.isFinite(product.price.mrp) || product.price.current <= 0 || product.price.mrp < product.price.current) errors.push('Price must be positive and MRP must be at least the current price.');
  if (!Array.isArray(product.benefits) || product.benefits.length !== 3) errors.push('Exactly 3 benefits are required.');
  if (!Array.isArray(product.faqs) || product.faqs.length !== 4) errors.push('Exactly 4 FAQs are required.');
  if (!Array.isArray(product.gallery) || product.gallery.length !== 3) errors.push('Exactly 3 gallery slides are required.');
  if (!Array.isArray(product.reviews) || product.reviews.length !== 6) errors.push('Exactly 6 reviews are required.');
  if (Array.isArray(product.reviews) && product.reviews.some((review) => !Number.isInteger(review.rating) || review.rating < 1 || review.rating > 5)) errors.push('Every review rating must be an integer from 1 to 5.');
  if (product.price?.currency !== 'INR') errors.push('Currency must be INR.');
  const themeKeys = ['page', 'nude', 'sand', 'accent', 'deep', 'muted'];
  if (!product.theme || themeKeys.some((key) => !/^#[0-9A-Fa-f]{6}$/.test(product.theme[key] || ''))) errors.push('Theme must define page, nude, sand, accent, deep, and muted as six-digit hex colours.');
  if (!Array.isArray(product.brandPhrases) || product.brandPhrases.length < 3 || product.brandPhrases.some((phrase) => typeof phrase !== 'string' || !phrase.trim())) errors.push('At least 3 brand phrases are required.');
  return errors;
}

export function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[character]);
}
