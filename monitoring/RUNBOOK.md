
# Travel Observability - Alert Runbook

## Alert 1: High Booking Failure Rate

Trigger:
Booking failure rate exceeds 20%.

Investigation:
1. Check recent booking request IDs.
2. Inspect structured JSON logs.
3. Check database errors.
4. Verify booking input validation.

Resolution:
Fix the identified application or database problem.
Test a new booking and verify the failure rate.

## Alert 2: Slow Travel API

Trigger:
95th percentile API response time exceeds 1 second.

Investigation:
1. Inspect API response-time metrics.
2. Check database query performance.
3. Review application logs.
4. Check server resource usage.

Resolution:
Optimise slow queries and application operations.
Retest the API response time.

## Rollback Procedure

1. Stop further deployments.
2. Identify the last working application version.
3. Restore that version using the deployment platform.
4. Verify application health.
5. Test a booking before reopening the service.

## Escalation

Record the alert, affected request IDs,
investigation results and resolution in the incident log.
