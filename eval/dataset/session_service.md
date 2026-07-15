# Session Service PRD

## Overview
This document specifies the user session service for the web application.

## Performance
The session lookup must complete in under 50 milliseconds at the 99th percentile.

## Authentication
Users sign in with an email address and a password of at least 12 characters. If a sign-in attempt fails, the service returns HTTP 401 and shows the message "Incorrect email or password".

## Token Refresh
Each session uses a refresh token valid for 24 hours. If a refresh request fails, the client prompts the user to sign in again.

## Rate Limiting
After ten failed sign-in attempts within five minutes, the account is locked for thirty minutes.

## Sign Out
When a user signs out, the service revokes the refresh token and clears the session cookie.
