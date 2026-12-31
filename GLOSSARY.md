# NearBite

Hyperlocal food discovery and mess management platform connecting customers seeking affordable daily meals, mess owners digitising operations through AI, and regional administrators overseeing local food ecosystems.

## Language

### Actors & Roles

**Customer**:
A person (typically a bachelor, student, or working professional) who discovers nearby messes, compares meal prices, places orders, subscribes to meal plans, verifies visits, and submits reviews or complaints.
_Avoid_: User (when referring specifically to the diner role), client, buyer, consumer

**Mess Owner**:
A registered business operator who manages a mess's daily menus, thalis, prices, coupons, inventory, expenses, availability, and subscriptions.
_Avoid_: Vendor, merchant, partner, restaurant owner

**Regional Admin**:
An administrator assigned to oversee messes, affordability metrics, offers, complaints, and anomalies within a configured geographical radius.
_Avoid_: Superuser, moderator, manager

### Core Food & Discovery Concepts

**Mess**:
A local meal service providing daily home-style meals or thalis at a fixed physical location, subject to regional verification.
_Avoid_: Restaurant, outlet, store, listing

**Thali**:
A composed meal bundle sold for a single price and backed by an explicit list of constituent Menu Items (such as chapati, rice, dal, sabzi, and salad).
_Avoid_: Combo, platter, meal box (unless distinguishing takeaway packaging)

**Menu Item**:
An individual dish or accompaniment (with optional quantity specification and dietary tag) that may be sold standalone or included inside a Thali.
_Avoid_: Product, SKU, entry

**Dietary Preference**:
The food classification governing a Menu Item or Thali, specifically Vegetarian, Non-Vegetarian, or Jain.
_Avoid_: Tag, food type

**Effective Price**:
The final payable amount for a Thali after applying the best eligible Coupon and any applicable fee, distinct from the listed Original Price.
_Avoid_: Net price, sale price, discounted MRP

**Original Price**:
The listed base price of a Thali before any Coupon discount is applied.
_Avoid_: Sticker price, MRP, base rate

**Coupon**:
A time-bounded discount rule defined by a Mess Owner with explicit eligibility constraints (minimum order value, expiry, total usage limit, per-customer limit, applicable category, discount cap, and active status).
_Avoid_: Promo, voucher, deal

**Best Overall Value**:
The composite ranking score balancing Effective Price, verified Food Item count, customer rating, distance, and verified activity.
_Avoid_: Recommended sort, featured

### Trust, Activity & Verification

**Order**:
A confirmed meal request placed by a Customer for a Thali at a Mess, priced and Coupon-validated on the server.
_Avoid_: Transaction, purchase, booking

**Subscription**:
A recurring weekly or monthly meal plan between a Customer and a Mess.
_Avoid_: Membership, pass

**Verified Visit**:
A Customer check-in at a Mess confirmed by scanning a time-limited or Mess-bound QR token.
_Avoid_: Check-in (when unverified), walk-in

**Verified Review**:
A multi-axis rating (taste, hygiene, quantity, affordability) and comment submitted by a Customer who has a completed Order or Verified Visit at that Mess.
_Avoid_: Feedback, testimonial

**Complaint**:
A formal service, hygiene, pricing, or quantity issue lodged by a Customer against a Mess and tracked through investigation by a Regional Admin.
_Avoid_: Ticket, dispute, report

### Owner Operations & AI Governance

**AI Command**:
An instruction submitted by a Mess Owner via voice audio, uploaded menu image/PDF, or plain text in English, Hindi, or Marathi.
_Avoid_: Prompt, chat message

**Change Proposal**:
A structured, human-readable diff created by the AI Command pipeline holding extracted items, proposed prices, availability changes, coupon terms, and uncertainty flags awaiting Mess Owner approval.
_Avoid_: Draft mutation, pending task, AI output

**Audit Log**:
An immutable record of every approved business change, verification action, and administrative intervention, including actor, timestamp, before-state, and after-state.
_Avoid_: Activity feed, history log

### Regional Oversight

**Region**:
A named geographical operational area defined by a center coordinate and a configurable radius (e.g., 20 km) assigned to a Regional Admin.
_Avoid_: Zone, city, territory

**Underserved Area**:
A locality inside a Region with insufficient active messes or affordable Vegetarian Thalis relative to local demand.
_Avoid_: Dead zone, gap area

**Anomaly Alert**:
A flagged event requiring review, such as an unusual price spike, suspicious review burst, or suspected coupon abuse.
_Avoid_: Warning, error, notification
