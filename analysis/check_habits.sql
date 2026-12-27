WITH counts AS (
 SELECT a.customer_id,
 SUM(CASE WHEN date(placed_ist) BETWEEN '2026-08-03' AND '2026-09-27'
          AND time(placed_ist)>='04:00:00' THEN 1 ELSE 0 END) AS pre,
 SUM(CASE WHEN date(placed_ist) BETWEEN '2026-09-28' AND '2026-11-22'
          AND time(placed_ist)>='04:00:00' THEN 1 ELSE 0 END) AS post,
 SUM(CASE WHEN date(placed_ist) BETWEEN '2026-09-28' AND '2026-11-22'
          AND time(placed_ist)<'04:00:00' THEN 1 ELSE 0 END) AS night
 FROM assignments a LEFT JOIN deliveries d USING(customer_id) GROUP BY a.customer_id
), samples AS (
 SELECT 'All' AS sample,* FROM counts UNION ALL
 SELECT 'Prior active',* FROM counts WHERE pre>0
)
SELECT sample, CASE WHEN night>0 THEN 'Night buyers' ELSE 'No night purchases' END AS cohort,
 count(*) AS users, sum(night) AS nights, sum(pre) AS pre_orders, sum(post) AS post_orders,
 avg(pre) AS pre_mean, avg(post) AS post_mean, avg(post-pre) AS change,
 sum(pre>0) AS pre_active, sum(post>0) AS post_active
FROM samples GROUP BY sample,cohort ORDER BY sample,cohort;
