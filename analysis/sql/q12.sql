WITH groups AS (
    SELECT experiment_group, COUNT(*) AS users, SUM(orders) AS night_orders,
           AVG(orders) AS frequency
    FROM assigned_counts GROUP BY experiment_group
)
SELECT t.users AS free_users, t.night_orders AS free_orders, t.frequency AS free_frequency,
       c.users AS control_users, c.night_orders AS control_orders, c.frequency AS control_frequency,
       100.0 * (t.frequency / NULLIF(c.frequency, 0) - 1) AS lift_pct
FROM groups t CROSS JOIN groups c
WHERE t.experiment_group = 'free_delivery' AND c.experiment_group = 'control';
