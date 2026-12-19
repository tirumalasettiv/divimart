# DiviMart product requirements and competitor research

Dec 12, 2026 · Exported from the Claude Doc https://claude.ai/artifact/LwHA2akvJyAGgE2JHkWs1Z (the doc is the editable source; re-export after changes). Updated 2026-12-19.

## Summary and product goals

DiviMart is a mobile-first grocery staples app for four towns in coastal Andhra Pradesh (Avanigadda, Nagayalanka, Repalle, Nizampatnam), delivering rice, pulses, oils and vegetables once a week in one batch run. The national quick-commerce apps are built for 10-minute delivery in dense metros and largely do not operate in these towns, so the real competition is the local kirana, the weekly shandy (santha) and WhatsApp ordering. The product wins if it is cheaper and more reliable than the kirana for the monthly and weekly staples basket, and easier to use than WhatsApp.

Product goals for the first 12 months:

1. Make weekly staples ordering take under 2 minutes for a returning customer, in Telugu or English, on a low-end Android phone over a weak 3G/4G link.
2. Earn trust with first-time online buyers through Cash on Delivery, transparent weights and prices, and a no-questions replacement or refund for bad produce.
3. Run the operation profitably on a weekly batch: predictable demand at cutoff, accurate packing lists, one delivery route per town cluster, and clean COD reconciliation.
4. Reach repeat weekly ordering as the default habit, measured by 8-week retention, not by installs.

Out of scope for MVP: instant or same-day delivery, third-party sellers or a marketplace, and non-grocery categories.

## Market context: service area and audience

The four towns form a cluster on either side of the Krishna river delta: Avanigadda and Nagayalanka in Krishna district, and Repalle and the coastal fishing harbour town of Nizampatnam across the river in Bapatla district. They are agricultural and fishing towns surrounded by villages, with the nearest large cities (Vijayawada, Guntur, Machilipatnam, Tenali) roughly 30 to 90 km away (approximate road distances).

| Town | District | Pincode (main post office) | Nearest city with quick commerce |
| --- | --- | --- | --- |
| Avanigadda | Krishna | 521121 | Vijayawada |
| Nizampatnam | Bapatla | 522314 (to confirm) | Guntur |
| Nagayalanka | Krishna | 521120 (to confirm) | Vijayawada |
| Repalle | Bapatla | 522265 | Guntur |

Surrounding villages carry their own pincodes, so the serviceable-area table must be a list of pincodes plus named villages, maintained by the admin, rather than four values.

What the audience looks like, from national data and the project brief:

- **Online grocery is new to them.** E-commerce was about 4% of retail in Tier 2+ cities in FY25, against about 14% in the top eight and Tier 1 cities (Redseer, via [ClickPost](https://www.clickpost.ai/blog/cash-on-delivery-statistics-india)). Most customers will be placing their first-ever online grocery order with DiviMart.
- **Cash on Delivery is the default.** Meesho, the marketplace most skewed to small towns, shipped about 72% of orders as COD in Apr to Sep 2025, but 24% of COD shipments failed to reach the customer against 3.6% for prepaid ([ClickPost, citing the Meesho RHP](https://www.clickpost.ai/blog/cash-on-delivery-statistics-india)). COD must be offered, and failed-COD cost must be designed for.
- **WhatsApp and UPI are already habits.** On Bikayi, a WhatsApp storefront tool, 53% of sales came from Tier II and III towns and only 10% of orders were paid online in-app; the rest were COD or paid by GPay/PhonePe ([YourStory, Dec 2020](https://yourstory.com/2020/12/startup-bharat-small-towns-kasaragod-bahraich-dhenkanal-whatsapp-ecommerce)).
- **Telugu first, mixed literacy.** Assumption to validate in field interviews: many older shoppers read Telugu more comfortably than English, and some read neither fluently. Product names, units (kg, quintal, bag) and prices must be recognisable by picture and number, not by English text alone.
- **Low-end Android, patchy data.** Assumption to validate: entry-level Android phones, small storage, and 3G/4G that drops in villages and during monsoon.

## Competitor landscape and coverage of the four towns

No national grocery app has publicly announced service in Avanigadda, Nagayalanka, Repalle or Nizampatnam as of December 2026. The quick-commerce players stop at the district cities, and the scheduled-delivery players list cities that do not include these towns. The live alternatives for a resident today are the local kirana (often with phone or WhatsApp ordering and credit), the weekly santha, Reliance Smart or similar supermarkets in the bigger towns, and general e-commerce (Amazon, Flipkart, Meesho) for packaged goods by courier.

| Player | Model | Andhra Pradesh presence found | Delivers to the four towns? | Evidence |
| --- | --- | --- | --- | --- |
| Blinkit | 10-minute dark stores | Visakhapatnam, Vijayawada, then Kakinada, Rajahmundry, Guntur (Feb 2025) | No public evidence | [IndianTelevision, Feb 2025](https://indiantelevision.com/news-headline/blinkit-expands-in-andhra-pradesh-bringing-hyper-fast-delivery-to-three-more-cities/) |
| Swiggy Instamart | 10-minute dark stores | Vijayawada called a leading Tier 2 market (Dec 2025) | No public evidence | [Hans India, Dec 2025](https://www.thehansindia.com/andhra-pradesh/from-grocery-top-ups-to-premium-lifestyle-products-1033300) |
| Zepto, Flipkart Minutes, Amazon Now | 10 to 30-minute dark stores | Expanding to Tier 2; AP city lists not published | No public evidence | Dark-store economics need about 800 orders/day even in Tier 2 ([Business Standard, Dec 2025](https://www.business-standard.com/industry/news/blinkit-zomato-tailor-quick-commerce-for-india-s-tier-2-tier-3-cities-125123000066_1.html)) |
| BigBasket | Scheduled slots plus bb now quick delivery | Added Kakinada and Rajahmundry in 2022; Vijayawada, Guntur, Vizag | No public evidence | [Hans India, Feb 2022](https://www.thehansindia.com/business/bigbasket-expands-its-footprint-to-18-new-tier-2-and-3-cities-strengthening-its-pan-india-coverage-727639) |
| Amazon Fresh | 2-hour seller slots | 270+ cities; Tirupati is the only AP town named | No public evidence | [Business Standard, Sep 2025](https://www.business-standard.com/amp/companies/news/amazon-fresh-expands-270-cities-tier-2-3-india-125092901048_1.html) |
| JioMart | Store-fulfilled, under 30 minutes; also orders on WhatsApp | 1,000+ cities, 5,000 pincodes via 3,000 stores; no city list | Possible where a Reliance store is near; unverified | [Inc42, Oct 2025](https://inc42.com/?p=535608), [TechCrunch, Aug 2022](https://techcrunch.com/2022/08/29/meta-jiomart-whatsapp/) |
| DMart Ready | Order online, pick up or deliver from DMart | Has been exiting smaller cities | No | [Mint via Magzter, Oct 2025](https://www.magzter.com/en/stories/newspaper/Mint-Mumbai/DMART-READY-IN-METROS-AFTER-QCOMM-TRIPS-IT-IN-SMALL-CITIES) |
| ONDC buyer apps (Magicpin, Paytm, others) | Open network over local sellers | Depends on local sellers onboarding | Unlikely; retail orders fell from 6.5M to 4.6M a month (Oct 2024 to Feb 2025) | [Business Standard, May 2025](https://www.business-standard.com/companies/news/ondc-ecommerce-failure-struggles-india-125050501101_1.html) |
| SuperK | Franchised small-town supermarkets with standard pricing | 30+ towns in Rayalaseema (Kadapa) | No, but the closest model to DiviMart | [YourStory, May 2022](https://yourstory.com/2022/05/startup-bharat-retail-tech-startup-superk-andhra-pradesh/amp) |
| Local kirana and WhatsApp ordering | Phone or WhatsApp list, delivery by shop boy, credit (khata) | Every town | Yes, this is the incumbent | Field observation needed |

Coverage was checked against each company's published city lists and news. A live pincode check on JioMart for 521121 did not resolve the location, so live pincode checks on each app from a phone in each town remain an open task (see Open questions). Even if JioMart or Amazon serve some pincodes, the weekly staples basket (25 kg rice bags, pulses by the kg, local vegetables) is where a local operator with a weekly route can beat them on price and fit.

## Feature comparison

The features worth adopting are the ones that cut effort for repeat staples buying (reorder lists, scheduled slots, bulk packs), build trust for new online buyers (COD, open-box checks, fast refunds), and meet people in their language and channel (vernacular UI, WhatsApp). Quick-commerce speed is not one of them for a weekly model. The table reflects the apps' publicly visible features as of late 2026; cells marked "partial" vary by city or are limited.

| Feature | BigBasket | JioMart | Blinkit / Zepto / Instamart | Amazon Fresh | Local kirana (WhatsApp) | DiviMart MVP |
| --- | --- | --- | --- | --- | --- | --- |
| Delivery model | Scheduled slots and quick | Store-fulfilled, quick | 10-minute | 2-hour slots | Same day, informal | Weekly batch, fixed cutoff |
| Cash on Delivery | Yes | Yes | Yes, with limits | Yes | Yes, plus credit | Rice and pulses only; rest prepaid |
| UPI-first checkout | Yes | Yes | Yes | Yes | GPay/PhonePe to shop | Yes (Razorpay) |
| Telugu interface | Partial | Partial | Limited | Partial | Spoken Telugu | English first; Telugu switch when translation is ready |
| Order by WhatsApp | No | Yes (catalog and pay in chat) | No | No | Yes | Later (MVP: share cart and order updates) |
| Reorder / "my usual" list | Yes (smart basket) | Yes | Yes (buy again) | Yes | Shopkeeper remembers | Yes, one-tap weekly reorder |
| Bulk staples (25 kg rice, 5 kg dal) | Yes | Yes | Limited | Yes | Yes | Yes, core range |
| Local produce and brands | Limited | Limited | Limited | Limited | Yes | Yes |
| Price shown equals price paid | Mostly | Mostly | Handling, small-cart and surge fees reported | Mostly | Yes, but no printed bill | Yes, all-inclusive, no hidden fees |
| Refund for bad or missing items | App flow, wallet or source | App flow | App flow, wallet credit pushed | App flow | Shopkeeper replaces | Doorstep check, refund to source or replace next week |
| Human support | Chat, limited phone | Phone and chat | Mostly chatbot | Chat | Talk to owner | Phone and WhatsApp to a named local team |
| Credit / pay later | Via partners | Via partners | Via partners | Amazon Pay Later | Khata | Later, for verified repeat customers |

## Customer pain points with sources

Complaints against Indian grocery apps cluster in five areas: produce quality, missing or wrong items, refunds, hidden charges, and support that cannot be reached. More than 5.1 lakh complaints were registered against e-commerce and quick-commerce platforms on the National Consumer Helpline in 2025 ([Inc42](https://inc42.com/buzz/5-1-lakh-complaints-filed-against-ecommerce-platforms-in-2025-govt/)). Each pain point below maps to a DiviMart requirement in the Functional requirements section.

| Pain point | What customers report | Source | DiviMart response |
| --- | --- | --- | --- |
| Rotten or poor produce | Rotting vegetables and fruit, muddy items, expired packaged food | [The News Minute, Jun 2020 (JioMart)](https://www.thenewsminute.com/article/2-weeks-after-launch-jiomart-flooded-complaints-rotting-food-bad-delivery-126109) | Doorstep inspection; reject any line item at handover; photo-based complaint within 24 h |
| Quality complaint refused after delivery | Refund refused because the customer had shared the delivery OTP, though spoilage was inside the produce | [DesiDime (Zepto)](https://www.desidime.com/discussions/consumer-awareness-post-please-read-against-zepto-s-otp-based-rejection-of-food-quality-complaints?post_id=11257949) | Delivery OTP confirms receipt only; quality claims open for 24 h regardless |
| Missing or wrong items | Items charged but not delivered, wrong product, partial refunds | [RTI Wiki guide](https://righttoinformation.wiki/quick-commerce-refund-wrong-item-missing-blinkit-zepto-india), [Voxya (BigBasket)](https://voxya.com/consumer-complaints/items-missing/246707) | Packing checklist with scan per line; customer sees item-by-item bill before paying COD |
| Refunds as wallet credit or slow refunds | Store credit pushed instead of refund to source; promised refunds not credited | [RTI Wiki guide](https://righttoinformation.wiki/quick-commerce-refund-wrong-item-missing-blinkit-zepto-india) | Refund to original method by default; Razorpay refund status visible; COD refunds to UPI ID |
| Hidden fees and drip pricing | Handling and packaging fees shown only on invoice; membership added without clear consent; prices above MRP | [Inc42, Mar 2025](https://inc42.com/features/zepto-swiggy-blinkit-dark-patterns-quick-commerce-boom/), [Business Standard, Aug 2026 (CCPA fined Zepto ₹7 lakh)](https://www.business-standard.com/industry/news/ccpa-fines-indigo-zepto-bookmyshow-dark-patterns-quick-commerce-penalty-126080600580_1.html) | One all-inclusive price; delivery fee rule shown on home screen; never above MRP; no pre-ticked add-ons |
| Different prices on different phones | Same item priced higher on iPhone than Android in influencer and Inc42 tests | [Inc42, Mar 2025](https://inc42.com/features/zepto-swiggy-blinkit-dark-patterns-quick-commerce-boom/) | One published price list per week for everyone |
| Late or cancelled deliveries | Late, cancelled, or prepaid orders marked delivered but never arrived | [The News Minute, Jun 2020](https://www.thenewsminute.com/article/2-weeks-after-launch-jiomart-flooded-complaints-rotting-food-bad-delivery-126109), [Kimola review sample (BigBasket)](https://kimola.com/reports/unveil-the-customer-sentiment-bigbasket-app-review-analysis-google-play-en-in-155245) | Fixed delivery day with a published route window per village; "out for delivery" SMS with the driver's number |
| Listed but out of stock | Item shown on the website but unavailable in the app or at fulfilment | [Kimola review sample (BigBasket)](https://kimola.com/reports/unveil-the-customer-sentiment-bigbasket-app-review-analysis-google-play-en-in-155245) | Stock reserved at order time; customer picks a substitute rule (replace with similar, or refund) per item |
| Unreachable support | Chatbot-only support, unanswered emails, busy phone line | [RTI Wiki guide](https://righttoinformation.wiki/quick-commerce-refund-wrong-item-missing-blinkit-zepto-india), [The News Minute](https://www.thenewsminute.com/article/2-weeks-after-launch-jiomart-flooded-complaints-rotting-food-bad-delivery-126109) | A local phone and WhatsApp number answered by a person in Telugu during business hours |
| Clunky interfaces | More than half of ONDC users surveyed found the interface clunky; about a third reported weak service | [Business Standard, May 2025](https://www.business-standard.com/companies/news/ondc-ecommerce-failure-struggles-india-125050501101_1.html) | Picture-led catalog, large tap targets, 3-step checkout |

Two gaps remain. App-store reviews from Telugu-speaking small-town users were not available in any public aggregate, and Reddit discussion skews to metro users. Ten to fifteen short interviews with residents of the four towns before build would confirm which of these pain points matter most locally, especially around kirana credit and trust in online payment.

## Personas

Four personas cover the buying household and the operator. They are working hypotheses built from the project brief and the national data above, to be checked in local interviews.

| Persona | Who | Device and language | Needs | Fears |
| --- | --- | --- | --- | --- |
| Lakshmi, household buyer | 42, runs a family of five in a village near Avanigadda; buys rice monthly and vegetables weekly | Shared mid-range Android; reads Telugu, little English | Fair price on 25 kg rice and dal, fresh vegetables, delivery to the door | Paying online and not receiving goods; being cheated on weight |
| Ravi, young earner | 27, works in Repalle or commutes to Tenali; orders for parents | Own Android, comfortable with UPI and English | Order in two minutes, pay by UPI, track the delivery | Wasting time on calls; hidden fees |
| Venkateswara Rao, elder or remote family | 65, lives alone in Nizampatnam; children in Hyderabad or abroad pay | Basic smartphone or none; Telugu only | Someone orders for him, delivery he can rely on, cash or prepaid by family | Complicated screens, OTPs he cannot read |
| Suresh, DiviMart operator | Runs procurement, packing and the weekly delivery run with 2 to 4 staff | Laptop or tablet at the warehouse; phone on the route | Accurate demand at cutoff, packing lists, route manifest, COD reconciliation | Stock-outs after cutoff, failed COD deliveries, cash mismatches |

The third persona drives two requirements that national apps handle poorly: ordering on behalf of another household (a separate delivery address and recipient phone), and voice or assisted ordering through a phone call to DiviMart staff.

## User stories

Stories are grouped by journey and tagged MVP or Later. Acceptance criteria for MVP stories live in the Functional requirements table.

| ID | As a | I want to | So that | Phase |
| --- | --- | --- | --- | --- |
| US-01 | New customer | check whether my village is served before signing up | I don't waste time on an app that can't deliver to me | MVP |
| US-02 | New customer | sign up with my mobile number, an SMS OTP and a password, in Telugu | my account is mine and easy to get back into | MVP |
| US-03 | Customer | choose Telugu or English and switch at any time | I can read every screen | MVP |
| US-04 | Customer | browse by pictures and category, and search in Telugu or English, including spelling variants | I find "kandi pappu" or "toor dal" either way | MVP |
| US-05 | Customer | see the price per kg and the pack price, all-inclusive | I can compare with the kirana | MVP |
| US-06 | Customer | see this week's cutoff time and delivery day on the home screen | I know when to order and when it arrives | MVP |
| US-07 | Customer | reorder last week's basket in one tap and edit it | weekly shopping takes under two minutes | MVP |
| US-08 | Customer | pay by UPI, card, netbanking or Cash on Delivery | I use the method I trust | MVP |
| US-09 | Customer | edit or cancel my order until cutoff | I can fix mistakes without calling | MVP |
| US-10 | Customer | choose per item whether to accept a substitute or a refund if it is out of stock | I am not surprised at the door | MVP |
| US-11 | Customer | get SMS updates at order, packing, out-for-delivery and delivered | I know what is happening without opening the app | MVP |
| US-12 | Customer | check items at the door and reject a bad one, paying only for what I keep | I never pay for rotten produce | MVP |
| US-13 | Customer | report a problem with a photo within 24 hours and get a refund to source or a replacement next week | I trust the service enough to keep using it | MVP |
| US-14 | Customer | call or WhatsApp a local person in Telugu | I get help from someone who answers | MVP |
| US-15 | Family member | order and pay for my parents' address and phone | they get groceries even though I live elsewhere | MVP |
| US-16 | Customer | set up a standing weekly order | staples arrive without me remembering | Later |
| US-17 | Customer | order by voice or by sending a WhatsApp message | I don't have to type | Later |
| US-18 | Repeat customer | buy on monthly credit settled at the next delivery | it works like my kirana khata | Later |
| US-19 | Customer | refer a neighbour and both get a discount | I share something useful | Later |
| US-20 | Operator | set the weekly cutoff, delivery day and route windows | the schedule matches our capacity | MVP |
| US-21 | Operator | update stock and prices for the coming week in bulk | the catalog is accurate before orders open | MVP |
| US-22 | Operator | get a consolidated pick list and per-order packing slips at cutoff | packing is fast and accurate | MVP |
| US-23 | Operator | get a delivery manifest by town and village, with COD amounts | the driver knows the route and what to collect | MVP |
| US-24 | Delivery staff | mark each order delivered, partly rejected, or failed, and record cash or UPI collected | collections reconcile at the end of the run | MVP |
| US-25 | Operator | reconcile COD collected against expected per driver | cash leaks are caught the same day | MVP |
| US-26 | Operator | flag customers with repeated no-shows as COD defaulters | failed deliveries don't eat margin | MVP |
| US-27 | Operator | see demand forecasts from past weeks before procurement | we buy the right quantity at the mandi | Later |
| US-28 | Operator | place assisted orders for customers who phone in | non-app users can still buy | MVP |

## Functional requirements

MVP covers the full weekly loop for customer and operator: sign up, order, pay, pack, deliver, collect, resolve complaints. Later items deepen habit (standing orders, credit, WhatsApp ordering) once the loop is reliable. P0 means launch-blocking; P1 means MVP but can ship in the first month after launch.

### Customer app (PWA)

| ID | Requirement | Acceptance criteria | Priority | Stories |
| --- | --- | --- | --- | --- |
| FR-01 | Service-area check | Pincode or village picker before signup and at every address save; unserved areas get a "notify me" capture with phone number | P0 | US-01 |
| FR-02 | Signup and login | +91 mobile as unique ID; SMS OTP verifies the number; password set at signup (Argon2id); OTP-based password reset; lockout after repeated failures | P0 | US-02 |
| FR-03 | Language | English first; every string, product name, SMS and error goes through translation keys from day one; in-app English/Telugu switch built at launch and hidden until the Telugu translation is ready; numerals readable in both | P0 | US-03 |
| FR-04 | Picture-led catalog | Every product has a real photo, Telugu and English name, unit, pack size, price per kg or litre; categories shown as image tiles | P0 | US-04, US-05 |
| FR-05 | Search | Telugu and English, transliteration ("biyyam" finds rice), common local names and misspellings; zero-result searches logged for the catalog team | P0 | US-04 |
| FR-06 | Transparent pricing | One all-inclusive price per item, never above MRP; delivery-fee rule on the home screen (free delivery at ₹300 and above; below that, 10% of the item subtotal, fixed at checkout); no pre-ticked add-ons; same price on every device | P0 | US-05 |
| FR-07 | Weekly slot banner | Home screen shows the cutoff (Friday 5:00 PM IST) and delivery day (Sunday) in local time, with a countdown in the last 24 hours | P0 | US-06 |
| FR-08 | Cart and reorder | Persistent cart across devices; "order my usual" rebuilds last order with current prices and stock, editable before checkout | P0 | US-07 |
| FR-09 | Checkout | Three steps at most: address, payment, confirm; Razorpay UPI intent first, then cards and netbanking; COD only for COD-eligible categories (rice, pulses) with no amount limit; mixed carts split-pay; “Pay all online” preselected | P0 | US-08 |
| FR-10 | Order edit and cancel | Add, remove or cancel until cutoff; prepaid differences refunded automatically or charged via a new payment link | P0 | US-09 |
| FR-11 | Substitution preference | Per item: "replace with similar" or "refund"; default set in profile | P1 | US-10 |
| FR-12 | Notifications | Transactional SMS via MSG91 (DLT templates), English first and Telugu once translated, at order, packed, out for delivery with driver phone, delivered; web push where allowed | P0 | US-11 |
| FR-13 | Doorstep check and partial acceptance | Itemised bill shown on delivery; customer may reject any line; COD amount recalculated; prepaid rejected lines refunded automatically | P0 | US-12 |
| FR-14 | Complaints and refunds | Photo complaint within 24 h of delivery, per line item; refund to source by default (UPI ID for COD) or replacement next week; status visible; target resolution 48 h | P0 | US-13 |
| FR-15 | Human support | Tap-to-call and tap-to-WhatsApp to the local team on every order screen; hours shown | P0 | US-14 |
| FR-16 | Order for someone else | Address book with recipient name and phone separate from the account holder; recipient gets the SMS updates | P1 | US-15 |
| FR-17 | Share cart | Share a cart link over WhatsApp so a family member can review or pay | P1 | US-15 |
| FR-18 | Standing weekly order | Customer saves a recurring basket that is placed automatically each week, with a reminder before cutoff to edit or skip | Later | US-16 |
| FR-19 | WhatsApp and voice ordering | Order via WhatsApp Business catalog or by voice note transcribed into a draft cart for confirmation | Later | US-17 |
| FR-20 | Store credit (khata) | Credit limit for verified repeat customers, settled at next delivery; statements in the app | Later | US-18 |
| FR-21 | Referral | Referral code with credit to both on first delivered order; fraud checks on device and address | Later | US-19 |

### Operator console

| ID | Requirement | Acceptance criteria | Priority | Stories |
| --- | --- | --- | --- | --- |
| FR-30 | Schedule management | Configure cutoff, delivery day, route windows per village, holidays; changes notify affected customers | P0 | US-20 |
| FR-31 | Catalog and stock | Bulk price and stock update by CSV and in-screen; stock reserved at order placement; items auto-hidden at zero | P0 | US-21 |
| FR-32 | Cutoff processing | At cutoff: lock orders, produce a consolidated pick list by product and per-order packing slips with a checkbox per line | P0 | US-22 |
| FR-33 | Delivery manifest | Orders grouped by town and village in route order, with customer phone, address landmark, payment mode and COD due; printable and on mobile | P0 | US-23 |
| FR-34 | Delivery app (staff) | Mark delivered, partly rejected or failed with a reason; capture cash or UPI collected; proof of delivery on every order (customer signature plus rider photo with time and GPS); works offline and syncs later | P0 | US-24 |
| FR-35 | COD reconciliation | Per-driver expected vs collected, variances flagged, close-of-run report | P0 | US-25 |
| FR-36 | COD risk controls | Admin flags or clears a COD defaulter manually with a reason, never automatically; a flagged customer gets no COD; flag shown to admins and on the rider manifest, never to other customers; every change audited | P0 | US-26 |
| FR-37 | Assisted ordering | Staff place an order on behalf of a phone-in customer, with SMS confirmation to the customer | P0 | US-28 |
| FR-38 | Refund operations | Approve complaints, issue Razorpay refunds, record COD refunds to UPI; full audit trail | P0 | US-13 |
| FR-39 | Reports | Weekly sales, basket size, top items, stock-outs, complaint rate, COD failure rate by village | P1 | All |
| FR-40 | Demand forecast | Suggested procurement quantities from the last 8 weeks plus current orders | Later | US-27 |

## Non-functional requirements

The hardest constraints come from the device and network: the app must feel fast on an entry-level Android phone over a weak connection, and must never lose an order or a payment.

| Area | Requirement | Target |
| --- | --- | --- |
| Performance | First load on a mid-tier Android over slow 4G (Lighthouse mobile profile) | Largest Contentful Paint under 2.5 s; JS bundle under 200 KB gzipped on the home route |
| Low bandwidth | Images served as WebP/AVIF at device width, lazy-loaded; text-only fallback toggle | Catalog page under 500 KB |
| Offline tolerance | PWA caches catalog and cart; cart edits queue offline and sync; checkout clearly blocked offline | No cart loss on reconnect |
| Installability | Installable PWA with home-screen icon and Telugu app name | Passes PWA install criteria on Chrome Android |
| Accessibility and low literacy | Tap targets at least 48 px; icons with labels; numbers large; WCAG 2.1 AA contrast; text scales to 200% without breaking; optional audio for product names (Later) | Usability test: 4 of 5 first-time Telugu-only users complete an order unaided |
| Localisation | All strings externalised; Telugu font bundled (Noto Sans Telugu subset); dates and INR formatted per locale (₹1,25,000) | No hard-coded English strings in release builds |
| Availability | API and payment webhooks highly available around cutoff | 99.5% monthly; 99.9% in the 24 h before cutoff |
| Payments integrity | Server-side Razorpay order creation, signature verification, webhook-confirmed status, idempotent handlers, never trust client status | Zero orders marked paid without a verified webhook |
| Data correctness | Money in integer paise; timestamps UTC, displayed in IST; stock reservation transactional | No overselling at cutoff |
| Security | Argon2id passwords; short-lived access tokens with refresh rotation; OTP hashed, short expiry, attempt limits, resend cooldown, per-number and per-IP rate limits; secrets only in environment variables; OWASP ASVS L2 controls | Pen test before launch with no high findings open |
| Privacy and compliance | Digital Personal Data Protection Act 2023: consent notice in Telugu and English, purpose-limited data, deletion on request; DLT-registered SMS templates; Consumer Protection (E-Commerce) Rules: grievance officer named, complaint acknowledged in 48 h and resolved within one month; no dark patterns per CCPA 2023 guidelines | Legal review before launch |
| Observability | Structured logs, request tracing, alerts on payment webhook failures, OTP delivery failure rate and error spikes | On-call alert within 5 minutes |
| Scalability | Sized for weekly peaks in the hours before cutoff | Load-tested at 10x expected peak orders per minute |
| Browser support | Chrome Android last 3 versions, Samsung Internet, Safari iOS 16+ | Smoke tests pass on each |

## Success metrics

The north-star metric is weekly ordering households: unique households with a delivered order in a given week. Targets below are starting hypotheses for the first six months, to be reset after the first eight weeks of real data.

| Metric | Definition | Target (month 6) | Why it matters |
| --- | --- | --- | --- |
| Weekly ordering households | Unique delivery addresses with a delivered order that week | Set after pilot; track growth week over week | Habit, the core of the weekly model |
| 8-week retention | Share of first-time customers who order again in at least 4 of the next 8 weeks | 40% | Repeat use, not installs |
| Signup to first order | Share of verified signups placing an order within 14 days | 60% | Onboarding and trust |
| Reorder time | Median time from app open to order placed for returning customers | Under 2 minutes | Effort for the weekly basket |
| Telugu task success | First-time Telugu-only users completing an order unaided in usability tests | 80% | Low-literacy UX works |
| Order accuracy | Orders delivered with no missing or wrong line | 98% | Top national pain point |
| Quality complaint rate | Lines reported as bad per 100 lines delivered | Under 1.5 | Produce trust |
| Refund turnaround | Median time from approved complaint to refund initiated | Under 24 h | Refund pain point |
| COD failure rate | COD orders not accepted at the door | Under 8% (national COD failure is about 24% on Meesho) | Margin and logistics |
| On-time delivery | Orders delivered inside the published village window | 95% | Reliability of the weekly promise |
| Average basket value | Delivered order value in INR | Set after pilot | Unit economics of the batch route |
| Support contacts per order | Calls and WhatsApp chats per 100 orders | Under 10 | Product clarity |

## Open questions

Decided by the owner: orders close Friday 5:00 PM IST and deliver Sunday; Repalle (522265) is the pilot town; SMS OTP through MSG91; hosting on AWS Mumbai (ap-south-1); free delivery at ₹300 and above, otherwise 10% of the item subtotal; COD only for rice and pulses; COD defaulter flags are manual; English first with a Telugu switch shipped hidden until the translation is ready.

- [ ] Should the Sunday run cover all four towns in one route, or split by river bank (Avanigadda and Nagayalanka, then Repalle and Nizampatnam), and what are the per-village delivery windows?
- [ ] Who owns the DLT principal entity and template registration for MSG91, and when are the Telugu templates ready?
- [ ] Who translates and reviews Telugu product names and UI strings, and the target date for switching Telugu on?
- [ ] Exact serviceable pincodes and villages around each town, including the Nagayalanka (521120) and Nizampatnam (522314) pincodes.
- [ ] Live pincode checks on JioMart, Amazon Fresh, BigBasket, Blinkit, Zepto, Instamart and Flipkart Minutes from a phone in each town, to confirm no national player delivers groceries there.
- [ ] When an admin should clear a COD defaulter flag, and whether admins see a no-show count as a prompt (flags stay manual).
- [ ] Produce sourcing: local farmers and the mandi versus a Vijayawada wholesaler, and how freshness holds between procurement and the weekly run.
- [ ] Whether to offer kirana-style credit (khata) at launch for known customers, and the regulatory limits on doing so.
- [ ] Ten to fifteen field interviews in the four towns to validate personas, Telugu-first assumptions and the ranking of pain points.

## Sources

All pages opened on 12 December 2026.

- [Blinkit expands in Andhra Pradesh to Kakinada, Rajahmundry, Guntur](https://indiantelevision.com/news-headline/blinkit-expands-in-andhra-pradesh-bringing-hyper-fast-delivery-to-three-more-cities/) (IndianTelevision, 19 Feb 2025)
- [Swiggy Instamart 2025 report on Vijayawada](https://www.thehansindia.com/andhra-pradesh/from-grocery-top-ups-to-premium-lifestyle-products-1033300) (Hans India, 24 Dec 2025)
- [Blinkit and Zomato tailor quick commerce for Tier 2 and 3 cities](https://www.business-standard.com/industry/news/blinkit-zomato-tailor-quick-commerce-for-india-s-tier-2-tier-3-cities-125123000066_1.html) (Business Standard, Dec 2025)
- [BigBasket expands to 18 new Tier 2 and 3 cities](https://www.thehansindia.com/business/bigbasket-expands-its-footprint-to-18-new-tier-2-and-3-cities-strengthening-its-pan-india-coverage-727639) (Hans India, 3 Feb 2022)
- [Amazon Fresh expands to 270+ cities](https://www.business-standard.com/amp/companies/news/amazon-fresh-expands-270-cities-tier-2-3-india-125092901048_1.html) (Business Standard, 29 Sep 2025)
- [Reliance expands quick JioMart deliveries to 1,000 cities](https://inc42.com/?p=535608) (Inc42, 18 Oct 2025)
- [Meta and Jio launch grocery shopping on WhatsApp](https://techcrunch.com/2022/08/29/meta-jiomart-whatsapp/) (TechCrunch, 29 Aug 2022)
- [DMart Ready exits small cities](https://www.magzter.com/en/stories/newspaper/Mint-Mumbai/DMART-READY-IN-METROS-AFTER-QCOMM-TRIPS-IT-IN-SMALL-CITIES) (Mint via Magzter, 15 Oct 2025)
- [ONDC's struggles in e-commerce](https://www.business-standard.com/companies/news/ondc-ecommerce-failure-struggles-india-125050501101_1.html) (Business Standard, 5 May 2025)
- [SuperK revamping kiranas in Tier III Andhra Pradesh](https://yourstory.com/2022/05/startup-bharat-retail-tech-startup-superk-andhra-pradesh/amp) (YourStory, May 2022)
- [Small towns big on WhatsApp e-commerce (Bikayi)](https://yourstory.com/2020/12/startup-bharat-small-towns-kasaragod-bahraich-dhenkanal-whatsapp-ecommerce) (YourStory, Dec 2020)
- [Cash on delivery statistics India](https://www.clickpost.ai/blog/cash-on-delivery-statistics-india) (ClickPost, citing Meesho and Shadowfax filings, Redseer)
- [5.1 lakh complaints against e-commerce platforms in 2025](https://inc42.com/buzz/5-1-lakh-complaints-filed-against-ecommerce-platforms-in-2025-govt/) (Inc42, 13 Aug 2026)
- [Dark patterns behind the quick commerce boom](https://inc42.com/features/zepto-swiggy-blinkit-dark-patterns-quick-commerce-boom/) (Inc42, 16 Mar 2025)
- [CCPA fines Zepto and eight others for dark patterns](https://www.business-standard.com/industry/news/ccpa-fines-indigo-zepto-bookmyshow-dark-patterns-quick-commerce-penalty-126080600580_1.html) (Business Standard, 6 Aug 2026)
- [Quick commerce refunds for wrong or missing items](https://righttoinformation.wiki/quick-commerce-refund-wrong-item-missing-blinkit-zepto-india) (RTI Wiki)
- [Zepto OTP-based rejection of quality complaints](https://www.desidime.com/discussions/consumer-awareness-post-please-read-against-zepto-s-otp-based-rejection-of-food-quality-complaints?post_id=11257949) (DesiDime user post)
- [JioMart flooded with complaints two weeks after launch](https://www.thenewsminute.com/article/2-weeks-after-launch-jiomart-flooded-complaints-rotting-food-bad-delivery-126109) (The News Minute, 8 Jun 2020)
- [BigBasket Google Play review sample](https://kimola.com/reports/unveil-the-customer-sentiment-bigbasket-app-review-analysis-google-play-en-in-155245) (Kimola)
- [BigBasket missing items complaint](https://voxya.com/consumer-complaints/items-missing/246707) (Voxya)
