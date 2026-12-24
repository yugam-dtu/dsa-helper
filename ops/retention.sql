-- Run against Recall as the operator. Exclude accounts whose seventh UTC day is unfinished.
SELECT count(*) AS eligible_accounts,
       count(*) FILTER (WHERE returned_day7) AS returned_on_day_seven,
       round(100.0 * count(*) FILTER (WHERE returned_day7) / NULLIF(count(*), 0), 1) AS percent
FROM users
WHERE (joined_at AT TIME ZONE 'UTC')::date < (now() AT TIME ZONE 'UTC')::date - 7;

-- Volunteer comments only. Do not publish raw text.
SELECT pilot->>'comment' AS feedback
FROM users
WHERE pilot->>'joined' = 'true' AND pilot ? 'comment';
