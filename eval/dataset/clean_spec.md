# Login Service PRD

## Overview
This document specifies the login service for the web application.

## Performance
The login endpoint must respond in under 300 milliseconds at the 95th percentile.

## Authentication
Users authenticate with an email address and a password. Passwords must be at least 12 characters long.

## Failure Handling
If authentication fails, the service returns HTTP 401 and shows the message "Invalid credentials".
If the upload of a session token fails, the client retries up to three times before showing an error.

## Rate Limiting
After five failed attempts within ten minutes, the account is locked for fifteen minutes.
