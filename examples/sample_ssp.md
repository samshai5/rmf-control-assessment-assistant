# System Security Plan: Riverbend Benefits Portal (FICTIONAL)

<!-- Fictional system for demonstration. Several sections contain deliberate flaws for the assessor to find. -->

- System name: Riverbend Benefits Portal (FICTIONAL)
- Impact level: Moderate
- Last reviewed: 2026-09-15

## AC-1 Policy and Procedures
- Status: implemented
- Responsible role: Information System Security Officer (ISSO)
- Evidence: EV-001 (Access Control Policy v2.1)
- Evidence date: 2026-03-01

The Access Control Policy is owned by the ISSO and published on the internal compliance portal. It is reviewed annually by the Security Governance Board, and procedures are updated through the change management system after each review.

## AC-2 Account Management
- Status: implemented
- Responsible role: IAM Team Lead
- Evidence: EV-002 (Quarterly account review export)
- Evidence date: 2025-05-10

User, service, and administrator accounts are created through the identity management platform after manager approval. The IAM team reviews all accounts quarterly using an automated report and disables inactive accounts after 45 days.

## AC-2(1) Automated System Account Management
- Status: partially implemented
- Evidence: EV-003 (Provisioning workflow design)
- Evidence date: 2026-06-20

Account creation and disabling are automated through the identity platform for employees. Contractor accounts are still handled manually through service tickets.

## AC-3 Access Enforcement
- Status: implemented
- Responsible role: System Owner

Role-based access control is enforced by the application authorization layer and by database permissions. Access decisions are logged, and permissions are configured through the identity platform groups assigned at account creation.

## AC-6 Least Privilege
- Status: implemented
- Responsible role: ISSO
- Evidence: EV-004 (Privileged access list)
- Evidence date: 2026-08-02

We follow least privilege as required.

## AC-17 Remote Access
- Status: In progress
- Responsible role: Network Operations Manager
- Evidence: EV-005 (VPN configuration baseline)
- Evidence date: 2026-07-14

Remote access is permitted only through the corporate VPN. Connections are reviewed at [Assignment: frequency] and unauthorized methods are blocked at the firewall.

## AU-2 Event Logging
- Status: planned
- Responsible role: Security Operations Manager

Authentication, authorization, and administrative events will be logged to the central log platform. The logging configuration will be reviewed every quarter once the platform migration finishes.

## IA-2 Identification and Authentication (Organizational Users)
- Status: implemented
- Responsible role: IAM Team Lead
- Evidence: EV-007 (SSO configuration export)
- Evidence date: 2026-09-01

All organizational users sign in through the single sign-on service, which assigns each user a unique identifier. Shared accounts are prohibited and detected through monthly account scans.

## IA-5 Authenticator Management
- Status: not applicable

N/A.

## AC-99 Imaginary Control
- Status: implemented
- Responsible role: ISSO

This section references a control id that does not exist, to show the unknown-control check.
