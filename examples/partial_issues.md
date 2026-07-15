# Notification Service PRD

## Overview
This document specifies the notification delivery service for the platform.

## Throughput
The service should scale to handle a large volume of notifications.

## Delivery
Notifications are delivered over email and SMS. If delivery fails, the service retries up to three times, then writes the event to a dead-letter queue.

## Import
Users import their notification preferences from an uploaded CSV file.

## Preferences
The default channel is email. Users may switch to SMS at any time.
