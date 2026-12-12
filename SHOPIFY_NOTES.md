# Shopify mapping

The page template maps to a Shopify product template or theme section. Product name, subtitle, benefits, ingredients, serving steps, storage, FAQs, gallery descriptions, and theme colors can be product metafields (with repeatable lists represented by metaobjects). Shopify's product object should remain the source for live variant price and availability rather than duplicating those values in static JSON. The section reads the selected product data and renders the same layout for each product.

The offer banner maps to an announcement-bar section setting or metaobject with message, code, start/end timestamps, priority, and applicable product handles. Shopify theme settings/metafields can publish changes without a code deployment; the section should still validate dates and hide expired offers. The prototype's local JSON is only sample content, not a production source of truth.

