# Tawjeeh CRM — Beginner User Guide

## 1. What does CRM mean?

**CRM** stands for **Customer Relationship Management**.

A CRM is a system that helps an organization manage its relationship with potential and existing customers. Instead of keeping contact details, notes, follow-up tasks, and sales information in spreadsheets or personal messages, the organization stores them in one controlled workspace.

In Tawjeeh CRM, the “customers” are mainly students or applicants who are interested in education, orientation, or advisory services.

## 2. What is Tawjeeh CRM built for?

Tawjeeh CRM is a self-hosted lead-acquisition, student-guidance, and sales workspace. It is intended for education and advisory organizations that need to:

- Publish public application or campaign pages.
- Collect student applications and consent.
- Turn submitted applications into leads automatically.
- Evaluate and prioritize leads with a transparent score.
- Assign leads to sales advisors.
- Record advisor notes and follow-up information.
- Recommend suitable services from the organization’s catalog.
- Register sales and track their status.
- Monitor campaign, lead, recommendation, and conversion results.
- Manage staff accounts and permissions securely.

It replaces a workflow that might otherwise be spread across spreadsheets, paper forms, email, and individual employee notes.

This is a focused CRM. It does not include WhatsApp, SMS, Grafana, or Prometheus integrations. Password assistance is handled internally by an administrator; the application does not send password-reset emails or SMS messages.

## 3. Why is a new installation empty?

A fresh installation intentionally contains no sample business data. It creates only the initial administrator account configured during installation.

This prevents demonstration products, fake students, or test campaigns from appearing in a real installation. The administrator must first add the organization’s own settings, staff, products, and campaign.

The correct first-use order is:

1. Configure the organization.
2. Create staff users.
3. Create products or services.
4. Create and publish a campaign page.
5. Test the public application form.
6. Process the resulting lead.

## 4. Important terms

### Lead

A **lead** is a potential customer. In this project, it is normally a student or applicant who submits a public campaign form.

Example: Sarah completes a form because she wants help applying to a university in France. Tawjeeh creates a lead for Sarah.

### Campaign

A **campaign** is a public landing page with marketing content and an application form. Each campaign has its own name, URL slug, text, images, form sections, and publication status.

Example: “Study in France 2026” can be a campaign available at a URL such as:

```text
https://crm.example.com/p/study-france-2026
```

### Product

A **product** is something the organization offers or sells. It can be a service and does not have to be a physical item.

Examples:

- University orientation package
- Application review service
- Visa assistance package
- French language preparation
- Premium study-abroad support

### Recommendation

A **recommendation** connects a lead with one or more suitable active products. It includes a confidence value and a short French explanation.

### Assignment

An **assignment** connects a lead to the sales advisor responsible for following it.

### Conversion or sale

A lead is converted when the applicant purchases a service. The sale can then be tracked with its amount and current status, including later refund or cancellation changes where applicable.

## 5. Staff users and applicants are different

Tawjeeh has two different types of people:

1. **Staff users** sign in to the protected CRM. They are administrators, managers, or sales advisors.
2. **Applicants** complete a public campaign form. They become leads; they do not receive CRM accounts and cannot sign in to the staff workspace.

Only an administrator creates staff accounts and chooses their roles.

## 6. User roles and permissions

### Administrator (`admin`)

The administrator has full control of the CRM.

An administrator can:

- View the dashboard and all leads.
- Assign or reassign leads to sales advisors.
- Create, edit, and delete products, subject to data-integrity restrictions.
- Create, edit, duplicate, publish, unpublish, and delete campaigns.
- Upload campaign media.
- Create and manage staff accounts.
- Select a role for each user.
- Enable or disable user accounts.
- Reset a user’s password with a temporary password.
- Review password-assistance requests.
- Configure the organization, language, currency, timezone, and consent text.
- View system and AI information.
- Perform sales and lead-management work like a manager.

The administrator role should be limited to trusted people because it includes identity and system-management permissions.

### Manager (`manager`)

The manager supervises operational and sales work.

A manager can:

- View the dashboard and all leads.
- Assign and reassign leads to sales advisors.
- Create and edit products.
- Create, edit, duplicate, publish, and unpublish campaigns.
- Upload campaign media.
- Add notes and update lead information.
- Request or refresh recommendations.
- Register sales and update sale statuses.
- Delete leads when appropriate.

A manager cannot manage staff accounts or organization-level system settings. Product and campaign deletion is reserved for administrators.

### Sales advisor (`sales_agent`)

The sales advisor handles day-to-day follow-up with assigned applicants.

A sales advisor can:

- See only the leads assigned to them.
- Open and update an assigned lead.
- Add follow-up notes.
- View the product catalog.
- View campaign information.
- Request or refresh recommendations for an assigned lead.
- Register a sale and update its status.
- Update their own profile and password.

A sales advisor cannot see other advisors’ leads, reassign leads, manage users, change organization settings, or edit the product and campaign configuration.

### Permission summary

| Function | Administrator | Manager | Sales advisor |
| --- | :---: | :---: | :---: |
| View dashboard | Yes | Yes | No |
| View all leads | Yes | Yes | No |
| View assigned leads | Yes | Yes | Yes |
| Assign or reassign leads | Yes | Yes | No |
| Add notes and update accessible leads | Yes | Yes | Yes |
| Request recommendations | Yes | Yes | Yes, assigned leads only |
| Register and update sales | Yes | Yes | Yes, assigned leads only |
| View products and campaigns | Yes | Yes | Yes |
| Create or edit products | Yes | Yes | No |
| Create or edit campaigns | Yes | Yes | No |
| Delete products or campaigns | Yes | No | No |
| Manage users and password requests | Yes | No | No |
| Change organization settings | Yes | No | No |
| Update own profile and password | Yes | Yes | Yes |

## 7. Installing and starting the platform

### First installation

Requirements include an Ubuntu host, Docker Engine, and the Docker Compose plugin.

From the project directory, run:

```bash
./scripts/preflight.sh
./scripts/install.sh
```

The installer:

- Checks the host.
- Creates the `.env` configuration file.
- Generates application secrets.
- Builds and starts the containers.
- Applies database migrations.
- Configures Keycloak authentication.
- Creates the initial administrator.
- Runs smoke checks.

Open the URL stored in `PUBLIC_URL` and sign in with `INITIAL_ADMIN_USERNAME` and `INITIAL_ADMIN_PASSWORD` from the installation configuration.

Never commit or publicly share the `.env` file.

### Starting an existing installation

```bash
make up
make status
```

Useful operational commands:

```bash
make logs           # Follow application logs
make restart        # Restart the services
make down           # Stop the services
make test           # Run backend and frontend quality checks
make platform-test  # Test complete live CRM and role workflows
make demo-data      # Load or refresh the persistent guided-demo dataset
make backup         # Back up the database and uploaded files
```

## 8. Load a complete example dataset automatically

If you want to understand Tawjeeh before entering your organization’s real data, use the persistent demo-data loader after installation.

First confirm that the installation is healthy:

```bash
make status
```

Then run:

```bash
make demo-data
```

Read the confirmation and enter `y` to continue. For an already reviewed, non-interactive run, use:

```bash
./scripts/demo-data.sh --yes
```

The script authenticates with the initial administrator information from `.env`. If the administrator password has changed, it asks for the current password securely without displaying it. Automated environments may supply `TAWJEEH_ADMIN_USERNAME` and `TAWJEEH_ADMIN_PASSWORD` as process environment variables, but those values should never be committed to a file.

### What the loader creates

The loader creates or refreshes:

- One demo manager.
- Two demo sales advisors.
- Six realistic education and application services.
- Two published public campaigns.
- One draft scholarship campaign.
- Eight applicants with different academic, financial, language, and motivation profiles.
- Assignments distributed between the two demo advisors.
- Lead scores and purchase probabilities.
- Follow-up notes and lead history.
- Product recommendation jobs.
- Paid, pending, and cancelled sales.
- A populated management dashboard with multiple statuses and conversions.

The records are clearly identified:

- Staff usernames begin with `demo_`.
- Product and campaign names begin with `[Demo]`.
- Campaign slugs begin with `demo-`.
- Applicant email addresses use `demo.*@example.org`.

The script does not modify unrelated products, campaigns, applicants, or users. It is safe to run again: its own records are updated instead of being duplicated. A failed run can also be rerun to complete any remaining steps.

Demo staff passwords are reset to new temporary values on every run. The script prints the current credentials once at the end and does not write them to a file. Save them securely if you want to test each role. Every demo user must choose a personal password at first sign-in.

### Guided tour with the generated data

#### Tour 1 — Administrator view

1. Sign in with your initial administrator account.
2. Open **Dashboard** and review the populated status, campaign, recommendation, and sales summaries.
3. Open **Users** and compare the manager and sales-advisor roles.
4. Open **Products** and inspect the six `[Demo]` services, their categories, descriptions, prices, and active status.
5. Open **Campaigns** and compare the two published campaigns with the unpublished scholarship draft.
6. Open **Leads** and search for `demo.` to display the eight example applicants.
7. Open Sarah Benjelloun to inspect a converted client with a paid application package.
8. Open Omar Idrissi to inspect a contacted applicant with a pending language-preparation sale.
9. Open Imane Haddad to inspect a lost opportunity with a cancelled sale.
10. Try assigning a lead to a different advisor and review the resulting history entry.

#### Tour 2 — Public applicant experience

Open one of the URLs printed by the loader in a private browser window:

```text
PUBLIC_URL/p/demo-study-france-2026
PUBLIC_URL/p/demo-canada-graduate-pathway
```

Then:

1. Review the public campaign content without signing in.
2. Complete the multi-step form with a new email address.
3. Accept the consent statement.
4. Submit the application.
5. Return to the administrator workspace.
6. Find the newly created lead.
7. Verify its score, automatic advisor assignment, campaign source, and recommendation status.

Do not use one of the existing `demo.*@example.org` addresses for this manual test if you want a clearly separate lead.

#### Tour 3 — Manager experience

1. Sign out of the administrator account.
2. Sign in with `demo_manager` and the temporary password printed by the loader.
3. Choose a new password when prompted.
4. Review the dashboard and all leads.
5. Reassign a lead between Amina and Youssef.
6. Update a lead status and add a management note.
7. Create or edit a product and campaign.
8. Confirm that manager access does not include user or system administration.

#### Tour 4 — Sales-advisor isolation

1. Sign in as `demo_advisor_amina` with the temporary password printed by the loader.
2. Choose a new password when prompted.
3. Open **Leads** and confirm that Amina sees only leads assigned to Amina.
4. Open Lina Amrani and review the profile, score, notes, history, and recommendations.
5. Add a follow-up note and refresh recommendations.
6. Register a sale if you want to test conversion.
7. Sign out and repeat with `demo_advisor_youssef`.
8. Confirm that Youssef sees a different assigned-lead list.

#### Tour 5 — Recommendation and sale lifecycle

1. Open a demo lead that does not yet have a paid purchase.
2. Review the recommended products, confidence percentages, and French explanations.
3. Select **Refresh recommendations** to trigger a new asynchronous job.
4. Wait for `pending` and `processing` to change to the completed result.
5. Register one recommended service as a pending sale.
6. Change the sale to paid and confirm that the lead becomes a client.
7. Review the dashboard again and confirm that conversion and sold-product statistics changed.

### Moving from demo data to real data

The example records can safely coexist with later real records because they are visibly marked. When you no longer need them:

1. Delete the `demo.*@example.org` leads first, because they contain sale references.
2. Delete the `[Demo]` campaigns.
3. Delete the `[Demo]` products after their associated leads and purchases are gone.
4. Disable the `demo_` staff users from the Users page.
5. Create your organization’s real products, campaigns, staff accounts, and public links by following the next section.

Do not use `make clean` to remove demo records from a real installation. That command removes application volumes and is intended only for disposable environments.

## 9. First-time configuration: step by step

### Step 1 — Sign in as the initial administrator

Open `PUBLIC_URL`, continue to the secure sign-in page, and enter the initial administrator credentials.

The empty dashboard is normal because no campaign has collected an application yet.

### Step 2 — Configure the organization

Open **Settings** and configure:

- Organization name
- Default language
- Currency code
- Timezone
- English consent text
- French consent text

The consent text is displayed to applicants and saved with their submission. It should be reviewed by the organization before publishing a campaign.

### Step 3 — Create the team

Open **Users**, select **Add user**, and enter:

- First name
- Last name
- Username
- Valid work email
- Role
- Initial temporary password

Create at least:

- One manager, if the organization has a team supervisor.
- One sales advisor who will receive leads.

The system can generate a strong temporary password. Give it to the employee through a secure internal method. At first login, the employee is required to replace it with a personal password.

Creating or updating CRM users automatically synchronizes eligible sales advisors for lead assignment.

### Step 4 — Create the product catalog

Open **Products** and create the services that can be recommended and sold.

For example:

```text
Name: Premium University Orientation
Category: Orientation
Description: University selection, application review, and planning support.
Price: 2500
Status: Active
```

Create at least one active product before testing recommendations. Only active products can be recommended or added to a new sale.

Good product descriptions improve recommendation quality because the recommendation engine uses the name, category, description, and price.

### Step 5 — Create a campaign

Open **Campaigns** and create a landing page.

Configure:

- Internal campaign name
- Unique URL slug
- Public title and subtitle
- Marketing text
- Enabled application-form sections
- Optional images and alternative text
- Draft or published status

Example:

```text
Internal name: France 2026 Acquisition
Slug: study-france-2026
Title: Build your study plan in France
Subtitle: Tell us about your goals and receive personalized guidance.
```

Keep it as a draft while reviewing it. Use **Preview**, then choose **Publish** when it is ready.

### Step 6 — Share or test the public link

The campaign card displays its public URL:

```text
PUBLIC_URL/p/CAMPAIGN_SLUG
```

Open the link in a private browser window to see the same page an applicant will see. The applicant does not need to sign in.

Complete every required section, accept the consent statement, and submit the form.

### Step 7 — Confirm that a lead was created

After submission, Tawjeeh automatically:

1. Creates the lead.
2. Records the campaign source and consent information.
3. Calculates a lead score and purchase probability.
4. Assigns the lead to an available active sales advisor.
5. Queues product recommendations.
6. Makes the lead visible to administrators, managers, and its assigned advisor.

Open **Leads** to find the new application.

### Step 8 — Review and assign the lead

An administrator or manager opens the lead and checks:

- Contact and application details
- Academic profile
- Financial information
- Language levels and certificates
- Motivation and study objectives
- Score and estimated purchase probability
- Recommendation status and results
- Assigned sales advisor

The administrator or manager may reassign the lead to another sales advisor.

### Step 9 — Follow up with the applicant

The assigned sales advisor opens the lead, contacts the applicant outside the CRM, updates the lead information or status, and adds dated notes.

Example note:

```text
Called the applicant on 12 March. Interested in the premium package but needs to confirm the available budget with family.
```

Notes and important changes create a traceable history for the team.

### Step 10 — Review recommendations

Recommendations are normally requested automatically when the public form is submitted.

They are also triggered when important profile information changes, including academic, financial, language, motivation, certificate, or study-objective information. A staff member can use **Refresh recommendations** on the lead page to request them manually.

Recommendations are asynchronous, so their status can briefly be `pending` or `processing` before they appear.

### Step 11 — Register and track a sale

When the applicant agrees to purchase a service, select **Register sale** from a recommended product or the lead workflow.

The CRM stores:

- Product
- Amount
- Purchase date
- Sale status

The team can later update the sale status, for example when a payment is completed, cancelled, or refunded.

### Step 12 — Monitor the dashboard

Administrators and managers use the dashboard to monitor information such as:

- Total leads
- Leads by status
- Leads by campaign
- Qualification and conversion results
- Most recommended products
- Most sold products

The dashboard becomes useful after real applications and sales exist.

## 10. How lead scoring works

Lead scoring is a transparent, deterministic business calculation; it is separate from the AI model.

The score uses configured signals such as:

- Academic profile
- Financial capacity and budget
- Language level
- Motivation
- Compatibility
- Purchase intent

The result helps the team prioritize applicants. A high score does not guarantee a sale, and a low score should not automatically reject a person. It is a decision-support indicator for staff.

The scoring configuration can be managed centrally by the organization rather than being hard-coded into daily workflows.

## 11. How recommendations and AI are triggered

The recommendation engine selects suitable items only from the active product catalog. It never needs to invent a product.

It is triggered in three main ways:

1. Automatically after a public application is submitted.
2. Automatically after recommendation-relevant lead information changes.
3. Manually with **Refresh recommendations** on a lead.

When AI is enabled, Tawjeeh sends a limited student profile and the active product catalog to the configured OpenAI-compatible model endpoint. It requests up to the configured maximum number of products, a confidence value, and a concise French justification.

The AI prompt does not include the applicant’s name, email, phone number, address, or assigned advisor. It uses recommendation-relevant academic, financial, language, motivation, objective, and scoring data.

The application validates every model response:

- Unknown product IDs are rejected.
- Confidence is limited to a value between 0 and 1.
- The number of results is limited.
- Invalid output activates the deterministic fallback.

If AI is disabled or unavailable, the CRM still produces recommendations with its rules-based fallback. Therefore, a local model is optional and is not required to use the core CRM.

To enable a configured local model on a supported host, consult `.env.example` and run the project’s AI installation target where appropriate:

```bash
AI_MODEL="llama-3.2-3b-instruct" make ai-install
```

## 12. Passwords and personal profiles

Every authenticated staff user can open their account page to:

- Update their first name.
- Update their last name.
- Update their email address.
- Change their password after providing the current password.

Only an administrator can create accounts, change roles, enable or disable users, and issue temporary passwords.

If a user forgets their password:

1. The user selects **Forgot password?** on the sign-in page.
2. The user enters their username.
3. Tawjeeh creates an internal password-assistance request.
4. Administrators see the pending request in the Users area and notification indicator.
5. An administrator verifies the employee’s identity.
6. The administrator generates a temporary password and gives it to the employee securely.
7. The user signs in and chooses a new personal password.

No password-reset email or SMS is sent. The public confirmation remains generic so that an attacker cannot use the form to discover valid usernames.

## 13. Complete example

Assume an organization sells three services:

1. University Orientation — 1,000
2. Full Application Support — 2,500
3. French B2 Preparation — 800

The administrator creates these products and publishes a “Study in France 2026” campaign.

Sarah opens the public campaign link and submits this profile:

- Computer science student
- Academic score: 16.5/20
- Budget: 3,000
- French level: B1
- English level: C1
- Objective: study artificial intelligence in France

The CRM then:

1. Creates Sarah as a lead, not as a staff user.
2. Records the campaign and her consent.
3. Calculates her lead score and purchase probability.
4. Assigns her to an active sales advisor.
5. Recommends suitable active products, such as Full Application Support and French B2 Preparation.
6. Shows the recommendation confidence and French justification.

The manager checks the assignment. The assigned advisor contacts Sarah and records a note. Sarah selects Full Application Support, so the advisor registers that product as a sale. The dashboard then includes the lead, campaign, recommendation, and sale in its statistics.

That is the complete purpose of the application: **capture an interested applicant, understand the profile, assign responsibility, guide the conversation, recommend an appropriate service, and track the result.**

## 14. Recommended daily workflow

### Administrator

1. Review system and user notifications.
2. Process password-assistance requests.
3. Maintain users, roles, settings, and catalog governance.
4. Review global dashboard and lead activity.
5. Perform backups and periodic platform tests.

### Manager

1. Review the dashboard and new leads.
2. Check lead assignment and workload.
3. Reassign leads when necessary.
4. Review follow-up quality, recommendations, and sales progress.
5. Maintain products and campaigns with the administrator.

### Sales advisor

1. Open assigned leads.
2. Prioritize new or high-potential applicants.
3. Contact applicants.
4. Update lead status and information.
5. Add clear follow-up notes.
6. Review or refresh recommendations.
7. Register sales and keep their status current.

## 15. Before going live

Before sharing a campaign publicly:

- Confirm the organization name, language, currency, and timezone.
- Have the organization approve the consent text.
- Create real staff users and deactivate unused accounts.
- Create accurate products with current prices and descriptions.
- Ensure at least one active sales advisor exists.
- Preview and test every campaign form.
- Submit a test application and verify assignment and recommendations.
- Verify role restrictions with manager and sales-advisor test accounts.
- Run `make platform-test`.
- Configure TLS, firewall rules, backups, and secret rotation for an Internet-facing deployment.
- Remove test business records before opening the campaign to real applicants.

## 16. Where to find technical information

For installation, configuration, architecture, testing, backup, and diagnostic commands, see [README.md](README.md).

API documentation is available on a running installation at:

```text
/api/docs
```

Health endpoints are:

```text
/api/v1/health/live
/api/v1/health/ready
```
