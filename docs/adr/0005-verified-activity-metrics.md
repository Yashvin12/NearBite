# Verified database rows as sole source of ratings, popularity, and KPIs

All customer ratings (taste, hygiene, quantity, affordability), popularity counts (`order_count`, `visit_count`), owner analytics, and regional admin KPIs are aggregated directly from real relational rows (`orders`, `verified_visits`, `verified_reviews`, `coupon_redemptions`, `complaints`). Mess Owners cannot set arbitrary ratings or order counts. Development demo data lives exclusively in an explicit CLI seed script (`backend/scripts/seed_dev.py`) and is never hardcoded inside API handlers or frontend components.
