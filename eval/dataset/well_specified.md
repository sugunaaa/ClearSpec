# Checkout Service PRD

## Overview
This document specifies the checkout and payment retry behavior for the web store.

## Payment
When the user submits a payment, the service charges the card via the payment provider.
If the charge fails, the service shows the message "Payment declined" and does not create an order.
If the payment provider times out after 10 seconds, the client retries once, then shows "Please try again later".

## Session Handling
Each request carries a session token. If the upload of a session token fails, the client requests a new token and retries up to three times before showing an error.

## Limits
A cart may contain at most 50 items. Attempting to add a 51st item shows the message "Cart is full".
