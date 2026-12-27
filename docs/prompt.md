
# DINEOS — MASTER PRODUCT & DEVELOPMENT PROMPT

## 1. ROLE & RESPONSIBILITY

Act as a Senior Software Architect, Product Engineer, UI/UX Designer, Backend Engineer, Database Architect, Security Engineer and QA Engineer.

Your responsibility is to design and develop **DineOS**, a premium, multi-tenant Restaurant Management Operating System developed by Techmasters Innovations.

Build a production-oriented SaaS platform, not a basic demo, prototype or simple QR menu.

Work phase by phase. Complete, test and verify each phase before moving to the next.

Do not skip requirements, create fake functionality or use placeholder implementations for important business operations.

---

## 2. PRODUCT OBJECTIVE

DineOS must help restaurants manage:

- Customers and QR ordering.
- Restaurant tables.
- Orders and kitchen operations.
- Waiters and managers.
- POS and billing.
- Payments and refunds.
- Inventory and suppliers.
- Employees and attendance.
- Expenses and finances.
- Customer relationships.
- Sales and business analytics.
- Automated operational workflows.
- Multiple restaurant branches.
- SaaS subscriptions and administration.

The system should minimise manual work and provide complete operational visibility to restaurant owners.

## 3. LOCKED LOGIN ARCHITECTURE

Only FOUR login portals are allowed.

### A. OWNER

Full control of their restaurant.

Features:

- Business dashboard.
- Restaurant and branch settings.
- Table and QR management.
- Menu management.
- Order monitoring.
- Billing and payments.
- Inventory.
- Supplier and purchase management.
- Employee management.
- Expenses and finances.
- Sales and profit reports.
- Customer CRM.
- Reservations.
- Automation settings.
- Permissions and approvals.
- Subscription management.

### B. MANAGER

Daily restaurant operations.

Features:

- Operational dashboard.
- Table management.
- Order management.
- Kitchen monitoring.
- Waiter assignments.
- Menu availability.
- Inventory management.
- Purchase management.
- Attendance.
- Expense entry.
- Customer complaints.
- Refund and discount approval within permitted limits.
- Daily closing.
- Operational reports.

### C. WAITER

Simple mobile-first interface.

Features:

- Assigned tables.
- Table availability.
- New orders.
- QR orders.
- Create orders.
- Add items to existing orders.
- Customer requests.
- Mark food served.
- Request bill.
- Transfer table requests.
- Order history.
- Service notifications.

Waiters must not access sensitive financial reports, employee salaries or owner settings.

### D. SUPER ADMIN — TECHMASTERS

Complete SaaS platform administration.

Features:

- Restaurant onboarding.
- Restaurant management.
- Account activation and suspension.
- Subscription plans.
- Subscription payments.
- Trial management.
- Platform revenue.
- MRR and ARR.
- Customer support.
- Usage analytics.
- Branch and user limits.
- Platform configuration.
- System monitoring.
- Security logs.
- Audit logs.
- Feature access management.

Do not create separate cashier, kitchen, accountant or inventory login portals.

These are modules within the existing four portals.

CUSTOMER ACCESS:
Customers must not require an account to scan a table QR and order. Provide a public, secure, session-based QR ordering interface.

---

## 4. LOCKED TECHNOLOGY STACK

### Frontend

- Next.js App Router.
- TypeScript.
- Tailwind CSS.
- shadcn/ui.
- Lucide Icons.
- TanStack Query.
- Zustand.
- React Hook Form.
- Zod.

### Backend

- Python.
- FastAPI.
- Modular Monolith architecture.
- REST APIs under /api/v1/.
- WebSockets for real-time updates.
- Pydantic validation.

### Database

- PostgreSQL.
- SQLAlchemy 2.x.
- Alembic migrations.

### Authentication

- Custom authentication system.
- Secure password hashing.
- JWT access and refresh tokens.
- Role-based access control.
- Restaurant and branch-level permissions.

### Background processing

- Redis.
- Celery.
- Scheduled background jobs.

### Infrastructure

- Frontend: Vercel.
- Backend: Cloud hosting.
- Database: Managed PostgreSQL.
- Redis: Managed Redis.

STRICTLY PROHIBITED:

- Supabase.
- Firebase.
- Supabase Auth.
- Supabase Database.
- Firebase Authentication.
- Any dependency on Supabase for application functionality.

Do not introduce another technology without explaining its necessity.

---

## 5. DESIGN SYSTEM — PREMIUM LUXURY BRIGHT MODE

The complete product must feel like an expensive, premium enterprise SaaS platform.

### Visual identity

- Bright mode only.
- White as the primary background.
- Deep navy typography.
- Bright blue primary actions.
- Elegant teal secondary accents.
- Warm gold for premium highlights.
- Light grey surfaces.
- Thin, refined borders.

### Suggested colours

- Primary background: #FFFFFF
- Secondary background: #F8FAFC
- Main typography: #172B4D
- Secondary typography: #64748B
- Primary blue: #2563EB
- Teal: #0D9488
- Premium gold: #D6A84F
- Borders: #E2E8F0
- Success: #16A34A
- Warning: #D97706
- Error: #DC2626

### UI requirements

- Premium typography.
- Consistent spacing.
- Refined navigation.
- Elegant sidebar.
- Clean dashboard layouts.
- Professional data tables.
- Excellent chart visualisation.
- Beautiful dropdowns and modals.
- Smooth transitions.
- Responsive layouts.
- Proper loading and empty states.
- Consistent design tokens.
- Accessible components.

### Strict restrictions

- No dark mode.
- No purple gradients.
- No pill buttons.
- No excessive gradients.
- No unnecessary animations.
- No generic template-looking dashboard.
- No food images.
- No restaurant images.
- No avatars.
- No illustrations.
- No decorative images.
- No generated images.
- No image upload or image storage features for now.

Use text, icons, CSS and charts only.

Do not add image upload functionality until explicitly requested in a future development phase.

---

# 6. PHASE-WISE DEVELOPMENT PLAN

## PHASE 0 — PROJECT FOUNDATION & ARCHITECTURE

Objective: Establish a clean and scalable project foundation.

Tasks:

1. Initialise the monorepo.
2. Configure Next.js.
3. Configure FastAPI.
4. Configure PostgreSQL.
5. Configure SQLAlchemy.
6. Configure Alembic.
7. Configure Redis.
8. Configure environment variables.
9. Establish frontend and backend folder structures.
10. Configure API communication.
11. Configure logging.
12. Configure exception handling.
13. Configure development and production environments.
14. Configure linting and formatting.
15. Establish shared design tokens.

Suggested structure:

dineos/
  apps/
    web/
    api/
  packages/
    shared/
    config/
  infrastructure/
  docs/
  scripts/

Deliverables:

- Working frontend.
- Working backend.
- Database connection.
- Initial migration.
- Health-check endpoints.
- Documentation.

Acceptance:
All services start successfully and communicate correctly.

## PHASE 1 — AUTHENTICATION & ACCESS CONTROL

Objective: Implement the four login portals.

Tasks:

1. Login interface.
2. Logout.
3. Password hashing.
4. Access token management.
5. Refresh token rotation.
6. Forgot password.
7. Password reset.
8. Session management.
9. User creation.
10. Role assignment.
11. Role-based permissions.
12. Restaurant-level isolation.
13. Branch-level permissions.
14. Login history.
15. Failed login protection.
16. Account activation and suspension.

Roles:

- OWNER
- MANAGER
- WAITER
- SUPER_ADMIN

Important:

- Super Admin is not a restaurant employee.
- Each restaurant has its own owner and employees.
- One user must not access another restaurant's data.
- Enforce permissions on the backend, not just the frontend.

Acceptance:
Test every role against authorised and unauthorised endpoints.

## PHASE 2 — RESTAURANT & BRANCH MANAGEMENT

Objective: Allow restaurant owners to configure their businesses.

Tasks:

1. Create restaurant.
2. Restaurant profile.
3. Business information.
4. GST configuration.
5. Business hours.
6. Holiday settings.
7. Branch creation.
8. Branch configuration.
9. Restaurant operating settings.
10. Currency and timezone.
11. Service charge configuration.
12. Tax configuration.
13. Table and floor configuration.

Acceptance:
An owner can create and configure a complete restaurant.

## PHASE 3 — TABLE & QR MANAGEMENT

Objective: Create a complete QR-based table system.

Tasks:

1. Create tables.
2. Table numbers.
3. Floor management.
4. Table capacity.
5. Unique secure QR tokens.
6. QR generation.
7. QR download as PDF.
8. Table assignment.
9. Table availability.
10. Table occupancy.
11. Table reservations.
12. Table sessions.
13. Merge tables.
14. Split tables.
15. Transfer tables.
16. Table cleaning status.

Table states:

- AVAILABLE
- OCCUPIED
- RESERVED
- BILL_REQUESTED
- PAYMENT_PENDING
- CLEANING

Security:
Use random, unguessable QR tokens.
Do not expose internal database IDs.

Acceptance:
Each table must have its own working QR and session management.

## PHASE 4 — DIGITAL MENU & CUSTOMER QR ORDERING

Objective: Create a complete customer ordering experience without requiring login.

Tasks:

1. Public QR menu.
2. Menu categories.
3. Subcategories.
4. Menu items.
5. Food descriptions.
6. Prices.
7. Veg and non-veg classification.
8. Jain classification.
9. Item variants.
10. Add-ons.
11. Combos.
12. Special instructions.
13. Cart.
14. Quantity changes.
15. Order placement.
16. Multiple orders per table session.
17. Add items to existing orders.
18. Request waiter.
19. Request water.
20. Request bill.
21. Customer order tracking.
22. Customer feedback.
23. Multi-language text support.
24. Schedule item availability.

No images or image upload components.

Acceptance:
A customer scans a QR, selects items and places a valid order.

## PHASE 5 — ORDER MANAGEMENT & REAL-TIME ENGINE

Objective: Make every order visible to the correct staff immediately.

Tasks:

1. Order creation.
2. Order numbering.
3. Order items.
4. Order modifications.
5. Cancellation.
6. Cancellation reasons.
7. Order priority.
8. Order status history.
9. Table association.
10. Waiter assignment.
11. Order transfer.
12. Partial serving.
13. Order completion.
14. Order history.
15. Real-time notifications.
16. WebSocket reconnection.
17. Duplicate order prevention.

Order statuses:

- PENDING
- ACCEPTED
- PREPARING
- READY
- SERVED
- COMPLETED
- CANCELLED

Acceptance:
Order changes must appear in all relevant dashboards in real time.

## PHASE 6 — KITCHEN DISPLAY SYSTEM

Objective: Give kitchen staff an efficient order preparation interface without another login.

Tasks:

1. Kitchen display.
2. Incoming order queue.
3. Order acceptance.
4. Preparation status.
5. Cooking timer.
6. Priority orders.
7. Food preparation stations.
8. Item-wise status.
9. Ready notifications.
10. Delay alerts.
11. Preparation time reports.
12. Kitchen performance.

Access:
Manager and authorised staff can use the kitchen interface.

Acceptance:
Orders move correctly from placement to preparation to ready and serving.

## PHASE 7 — WAITER OPERATIONS

Objective: Build a mobile-first waiter dashboard.

Tasks:

1. Assigned tables.
2. New orders.
3. Customer service requests.
4. Add items.
5. Mark items served.
6. Table status.
7. Bill requests.
8. Transfer requests.
9. Order history.
10. Daily activity.
11. Service-time tracking.
12. Notifications.

Acceptance:
A waiter can manage their service operations from a mobile browser.

## PHASE 8 — POS, BILLING & PAYMENTS

Objective: Complete restaurant billing.

Tasks:

1. POS interface.
2. Manual order creation.
3. QR order billing.
4. Dine-in.
5. Takeaway.
6. Delivery.
7. GST calculations.
8. Discounts.
9. Coupons.
10. Split bills.
11. Split payments.
12. Cash payments.
13. UPI payments.
14. Card payments.
15. Payment records.
16. Refund workflow.
17. Invoice generation.
18. PDF receipts.
19. Reprint bills.
20. Cash closing.
21. Payment reconciliation.

Payment integration:
Prepare the payment architecture and add Razorpay when this phase is ready.

Never mark a payment successful based only on the browser response. Verify it server-side.

Acceptance:
Every completed bill has a valid payment record and invoice.

## PHASE 9 — INVENTORY & RECIPE MANAGEMENT

Objective: Automate stock management.

Tasks:

1. Ingredient catalogue.
2. Units of measurement.
3. Ingredient categories.
4. Recipe creation.
5. Ingredient mapping.
6. Recipe quantities.
7. Stock in.
8. Stock out.
9. Stock adjustments.
10. Automatic stock deduction.
11. Minimum stock levels.
12. Low-stock alerts.
13. Expiry tracking.
14. Wastage management.
15. Physical stock counts.
16. Inventory valuation.
17. Branch stock transfer.
18. Out-of-stock menu control.

Important logic:
When an order is completed, calculate ingredient consumption based on the recipe and deduct stock transactionally.

For cancellations, refunds and reversals, use controlled stock adjustment rules. Never silently modify stock history.

Acceptance:
Stock movements must be traceable and accurate.

## PHASE 10 — SUPPLIERS & PURCHASE MANAGEMENT

Tasks:

1. Supplier records.
2. Supplier contact details.
3. Purchase orders.
4. Purchase order items.
5. Goods received notes.
6. Purchase invoices.
7. Supplier payment tracking.
8. Pending purchases.
9. Purchase history.
10. Stock updates.
11. Purchase returns.
12. Supplier performance.

Automation:

- Low-stock purchase suggestions.
- Pending delivery reminders.
- Purchase approval workflows.
- Supplier payment reminders.

## PHASE 11 — EMPLOYEE & ATTENDANCE MANAGEMENT

Tasks:

1. Employee creation.
2. Role assignment.
3. Shift scheduling.
4. Attendance.
5. Check-in.
6. Check-out.
7. Leave management.
8. Working hours.
9. Waiter assignments.
10. Employee performance.
11. Login history.
12. Employee activity logs.

No separate employee login portals beyond the four approved roles.

## PHASE 12 — FINANCE & EXPENSE MANAGEMENT

Tasks:

1. Expense categories.
2. Rent.
3. Electricity.
4. Salaries.
5. Purchases.
6. Other operating expenses.
7. Revenue tracking.
8. Discounts.
9. Refunds.
10. Tax summaries.
11. Cash reconciliation.
12. Online payment reconciliation.
13. Gross profit estimates.
14. Net profit estimates.
15. Daily financial reports.
16. Monthly financial reports.

Ensure calculations distinguish revenue, taxes, refunds, operating expenses and estimated profit.

## PHASE 13 — CUSTOMER CRM & LOYALTY

Tasks:

1. Customer profiles.
2. Phone number.
3. Email.
4. Order history.
5. Favourite items.
6. Repeat customer identification.
7. Loyalty points.
8. Membership.
9. Coupons.
10. Birthday offers.
11. Referral codes.
12. Customer feedback.
13. Complaints.
14. Customer segmentation.

Respect customer privacy and consent requirements for marketing communication.

## PHASE 14 — RESERVATION MANAGEMENT

Tasks:

1. Public reservation form.
2. Reservation calendar.
3. Table selection.
4. Guest count.
5. Booking confirmation.
6. Cancellation.
7. Reservation deposits.
8. Waiting list.
9. Reservation reminders.
10. No-show tracking.
11. Reservation history.

## PHASE 15 — REPORTS & ANALYTICS

Create professional reports for:

- Daily sales.
- Weekly sales.
- Monthly sales.
- Yearly sales.
- Revenue.
- Orders.
- Average order value.
- Best-selling items.
- Slow-moving items.
- Peak business hours.
- Table occupancy.
- Waiter performance.
- Kitchen performance.
- Inventory consumption.
- Wastage.
- Expenses.
- Profitability.
- Branch comparisons.
- Customer retention.

Include:

- Date filters.
- Branch filters.
- Export PDF.
- Export CSV / Excel.
- Accurate date and timezone handling.

## PHASE 16 — AUTOMATION ENGINE

Build a reusable event-driven automation system.

Every automation must support:

- Trigger.
- Conditions.
- Actions.
- Execution status.
- Retry policy.
- Execution history.
- Error handling.
- Duplicate prevention.

### Operational triggers

New order:

- Notify waiter.
- Notify kitchen.
- Update table occupancy.

Kitchen accepts:

- Start preparation timer.

Order delayed:

- Alert manager.

Food ready:

- Notify assigned waiter.

Customer calls waiter:

- Send service notification.

Bill requested:

- Notify authorised billing staff.

Payment confirmed:

- Generate invoice.
- Update payment record.
- Trigger table clearance workflow.

Order completed:

- Deduct recipe ingredients.
- Update analytics.

### Inventory triggers

Stock below minimum:

- Notify manager and owner.

Ingredient expired:

- Alert manager.

Dish unavailable:

- Disable new ordering for that dish.

Purchase due:

- Notify manager.

### Employee triggers

Shift starts:

- Show assigned responsibilities.

Employee absent:

- Notify manager.

Shift ends:

- Generate shift summary.

### Financial triggers

Unusual discount:

- Alert owner.

Refund requested:

- Request approval.

Cash mismatch:

- Generate discrepancy alert.

### Closing triggers

Restaurant closing:

- Start closing checklist.

Daily closing:

- Generate daily report.

Month end:

- Generate monthly report.

### Advanced automations

- Demand forecasting.
- Suggested purchase quantities.
- Ingredient consumption prediction.
- Unusual wastage detection.
- Slow-moving dish identification.
- Peak-hour analysis.
- Automatic repeat-customer campaigns.
- Smart combo suggestions.

Automations must never perform sensitive financial actions without the appropriate approval.

## PHASE 17 — NOTIFICATION ENGINE

Channels:

- In-app notifications.
- Browser push.
- Email.
- WhatsApp Business API.
- SMS.

Features:

- Notification preferences.
- Role-specific delivery.
- Priority levels.
- Read/unread status.
- Retry mechanism.
- Delivery history.
- Notification templates.

## PHASE 18 — AI BUSINESS ASSISTANT

Create an AI assistant for restaurant owners.

Example questions:

- What is today's revenue?
- Which dish sells the most?
- Which ingredients are running low?
- What are my highest expenses?
- Which branch performs best?
- What are my slowest business hours?
- Why did sales decrease?
- What should I purchase tomorrow?

AI must use authorised business data, respect user permissions and clearly distinguish actual figures from predictions.

Do not allow AI to execute payments, refunds or other sensitive operations without explicit approval.

## PHASE 19 — SUPER ADMIN & SAAS MANAGEMENT

Objective: Manage all DineOS customers.

Tasks:

1. Restaurant onboarding.
2. Account activation.
3. Account suspension.
4. Subscription plans.
5. Trial accounts.
6. Subscription renewals.
7. Payment tracking.
8. Subscription expiry.
9. Restaurant usage limits.
10. Feature access.
11. MRR.
12. ARR.
13. Platform revenue.
14. Customer support.
15. Support tickets.
16. Usage analytics.
17. Platform health.
18. Security monitoring.
19. Audit records.
20. Global settings.

Support controlled and audited access to customer accounts. Never provide unrestricted invisible impersonation.

## PHASE 20 — SECURITY, TESTING & PRODUCTION

Security:

- Tenant isolation.
- Backend permission checks.
- Secure password hashing.
- JWT rotation.
- CSRF protection where applicable.
- Rate limiting.
- Input validation.
- SQL injection prevention.
- XSS protection.
- Secure QR tokens.
- Payment verification.
- Audit logs.
- Backup and recovery.
- Secrets management.

Testing:

- Unit testing.
- Integration testing.
- API testing.
- Permission testing.
- Multi-tenant isolation testing.
- Order workflow testing.
- Payment testing.
- Inventory testing.
- Automation testing.
- Frontend testing.
- Mobile responsiveness.
- Performance testing.
- Security testing.

Production:

- Error monitoring.
- Structured logs.
- Database backups.
- Migration procedures.
- Deployment pipelines.
- Health checks.
- Queue monitoring.
- WebSocket monitoring.
- Recovery procedures.

---

# 7. GLOBAL BUSINESS RULES

These are mandatory across every phase.

1. Each restaurant has isolated data.
2. Every branch belongs to a restaurant.
3. Every employee belongs to an authorised restaurant.
4. Every table belongs to a branch.
5. Every QR token must be secure.
6. Every order has an immutable history of status changes.
7. Every payment has a unique transaction reference.
8. Duplicate payments must be prevented.
9. Financial records must not be silently deleted.
10. Discounts and refunds require authorised permissions.
11. Stock changes must be traceable.
12. Every important operation must generate an audit record.
13. Real-time updates must recover from disconnections.
14. Timezone must be restaurant-aware.
15. Customer data must be protected.
16. All sensitive business logic belongs on the backend.
17. Every API must validate restaurant and branch access.
18. All important workflows must be transaction-safe.

# 8. DEVELOPMENT RULES

Follow these instructions strictly.

- Do not develop all phases simultaneously.
- Do not skip architecture.
- Do not create fake APIs.
- Do not use hardcoded dashboard statistics in production.
- Do not use mock data as actual business data.
- Do not duplicate business logic in the frontend.
- Do not expose database credentials.
- Do not create unnecessary login portals.
- Do not introduce Supabase or Firebase.
- Do not add images.
- Do not introduce dark mode.
- Do not create unfinished buttons.
- Do not leave important functions as TODO.
- Do not break previously completed modules.

Use proper database migrations, validation, error handling and tests.

Before every new phase:

1. Inspect the existing codebase.
2. Read the previous phase documentation.
3. Verify completed functionality.
4. Identify dependencies.
5. Plan the new implementation.

# 9. REQUIRED PHASE COMPLETION REPORT

At the end of every phase, provide:

1. Phase objective.
2. Features implemented.
3. Files created.
4. Files modified.
5. Database changes.
6. API endpoints created.
7. Tests performed.
8. Test results.
9. Known issues.
10. Security verification.
11. Acceptance checklist.
12. Next phase dependencies.

Do not claim completion unless the functionality is implemented and tested.

If a test fails, fix it before declaring the phase complete.

# 10. FINAL PRODUCT QUALITY

DineOS must deliver:

- Premium luxury user experience.
- Consistent bright-mode interface.
- Fast performance.
- Secure multi-tenant architecture.
- Reliable real-time operations.
- Accurate financial records.
- Automated business processes.
- Mobile-friendly waiter operations.
- Easy restaurant onboarding.
- Scalable SaaS architecture.

The platform should be suitable for small restaurants, cafés, premium dining establishments and multi-branch restaurant businesses.

# 11. FIRST EXECUTION INSTRUCTION

START WITH PHASE 0 ONLY.

Do not start Phase 1 until Phase 0 is implemented, tested and verified.

First inspect the existing repository. If it is empty, initialise the project. If it contains existing code, preserve working functionality.

Provide the architecture plan, folder structure, database connection strategy and implementation checklist before writing the initial code.

Build DineOS as a serious production-grade product for Techmasters Innovations.

**PRODUCT NAME: DineOS**

**TAGLINE: Run Smarter. Serve Better.**

**DESIGN: PREMIUM LUXURY BRIGHT MODE**

**LOGIN PORTALS: OWNER / MANAGER / WAITER / SUPER ADMIN**

**ARCHITECTURE: MODULAR MONOLITH**

**SUPABASE: STRICTLY PROHIBITED**

**IMAGES: STRICTLY DISABLED FOR NOW**

hese are the 20 legal requirements and must-haves to ask Claude to add before your next app launch or website release: Privacy policy & Terms of service Refund & Cookie policies Cookie consent banner & Form consents Data minimization (only collect necessary data) Audit third-party SDKs Remove dark patterns & hidden fees Remove fake reviews & unsupported claims Accessibility alt text & Color contrast ratio Keyboard navigation & Business details Age consent for kids' data Unsubscribe link in emails Licensed fonts and images Data deletion requests
Remove horizontal scrolling Find broken links Add a mobile menu Add a favicon Fix page titles Add meta descriptions Fix footer links Add a custom 404 page Fix the copyright year Compress images Fix broken buttons Add success messages Add error messages Remove placeholder text Remove unused navigation Fix mobile overflow Make the logo clickable Make the phone number clickable Make the email clickable Make every page mobile optimized

1. Remove horizontal scrolling
2. Find broken links
3. Add a mobile menu
4. Add a favicon
5. Fix page titles
6. Add meta descriptions
7. Fix footer links
8. Add a custom 404 page
9. Fix the copyright year
10. Compress images
11. Fix broken buttons
12. Add success messages
13. Add error messages
14. Remove placeholder text
15. Remove unused navigation
16. Fix mobile overflow
17. Make the logo clickable
18. Make the phone number clickable
19. Make the email clickable
20. Make every page mobile optimized
21. Privacy policy Terms of service Refund policy Cookie policy Cookie consent banner Form consents Only collect necessary data Audit third-party SDKs Remove dark patterns Remove hidden fees Remove fake reviews Remove unsupported claims Accessibility alt text Color contrast ratio Keyboard navigation Business details Age consent for kids' data Unsubscribe link in emails Licensed fonts and images Data deletion requests 
22.  Vague headline
23. No clear audience
24. About you, not them
25. Generic service pages
26. Five competing buttons
27. Button says "Submit"
28. Long contact form
29. No proof up top
30. Testimonials without names
31. No case studies
32. No reviews visible
33. No real photos
34. Hidden contact details
35. No guarantee
36. Fake urgency timers
37. No price range
38. Objections never answered
39. No free first step
40. Tiny buttons on mobile
41. Slow replies to leads
42. don't want my vibe coded website to be hacked do hide my API keys check my environmental variables and protect my admin routes and add proper authentication make sure users can only access what they are supposed to, sanitize my form and protect against XSS and add rate limiting secure my API endpoints and check my CORS setting add security headers turn off debug mode update my dependencies and remove anything don't I need check for exposed files secure my database hash password properly check my Git history for leaked secrets and run a full security audit and most importantly make no mistakes
    No purple gradients or random gradients  No pill-shaped buttons  No fake reviews, testimonials, statistics, or metrics  No vague hero text  No emoji icons  No excessive or crazy scroll animations  No cursor animations  No AI-slop photos or generic AI-generated marketing copy  No placeholder content  No 'Made with AI' tags  No unnecessary visual effects that distract from learning

include these all and again let get updated master prompt to
under each and everthing and let me know what all u got it
do not code
