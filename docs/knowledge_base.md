# AcmeCloud Help Center

AcmeCloud is a fictional SaaS platform for storing and analysing business data.  
This knowledge base contains support documentation for customers.

---

## Password Reset

Users can reset their password by clicking "Forgot password" on the login page.  
A reset email will be sent to the registered address and expires after 15 minutes.  
If the email expires, the user must request a new reset link.

---

## Two-Factor Authentication (2FA)

AcmeCloud supports Time-based One-Time Password (TOTP) apps such as Google Authenticator and Microsoft Authenticator.  
SMS authentication is not supported.  
2FA can be enabled in Account Settings -> Security.

---

## Changing Email Address

Users can change their email address from Account Settings -> Profile.  
A verification email must be confirmed before the change takes effect.

---

## Account Lockout

After 5 failed login attempts within 10 minutes, an account is temporarily locked for 15 minutes.  
Administrators cannot bypass lockouts.

---

## Subscription Tiers

AcmeCloud offers three plans:

Free - basic storage and dashboard access  
Pro - advanced analytics and API access  
Enterprise - unlimited storage and SSO support

---

## Billing Cycle

Subscriptions renew automatically every 30 days.  
Annual billing provides a 10% discount.

---

## Refund Policy

Refunds are available within 14 days of the initial purchase.  
Renewal charges are not refundable unless required by law.

---

## API Rate Limits

Free tier: 100 requests per minute  
Pro tier: 1000 requests per minute  
Enterprise tier: unlimited burst with fair use policy

Rate limit errors return HTTP 429.

---

## API Authentication

The API uses bearer tokens.  
Tokens can be generated from Settings -> Developer -> API Keys.  
Tokens should never be shared publicly.

---

## Data Export

Users can export their data as CSV or JSON from the dashboard.  
Exports larger than 1GB are delivered via download link.

---

## Webhooks

Webhooks notify external services when data changes.  
Supported events include: dataset.created, dataset.updated, dataset.deleted.

Retries occur every 5 minutes for up to 1 hour if the endpoint fails.

---

## Organisation Roles

Owner - full access including billing  
Admin - manage users and datasets  
Member - read/write data  
Viewer - read-only access

---

## Inviting Users

Admins can invite users via email.  
Invitations expire after 7 days.

---

## Deleting an Account

Accounts can be deleted in Settings -> Danger Zone.  
Deletion is permanent after 7 days.

---

## Data Retention

Deleted datasets remain recoverable for 7 days.  
After that period they are permanently removed.

---

## Single Sign-On (SSO)

SSO is available only on the Enterprise plan.  
Supported providers: Okta, Azure AD, Google Workspace.

---

## Storage Limits

Free: 1 GB  
Pro: 100 GB  
Enterprise: unlimited storage

Uploads exceeding the limit are rejected.

---

## Supported Browsers

AcmeCloud supports the latest versions of Chrome, Firefox, Safari, and Edge.  
Internet Explorer is not supported.

---

## Support Contact

Support is available via email at support@acmecloud.example.  
Enterprise customers also receive a dedicated account manager.
