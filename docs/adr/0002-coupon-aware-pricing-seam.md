# Single backend Pricing Engine seam for coupon-aware pricing

All coupon validation (active flag, expiry window, minimum order value, total and per-customer usage limits, dietary/category scope, discount cap) and Effective Price calculation live in one pure domain module: `PricingEngine`. Discovery search, price comparison, mess detail pages, and order checkout all call this single module so customers never see an expired, ineligible, or frontend-fabricated discount.
