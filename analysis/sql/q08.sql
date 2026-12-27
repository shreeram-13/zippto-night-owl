SELECT SUM(orders >= 2) AS repeaters, COUNT(*) AS buyers,
       100.0 * SUM(orders >= 2) / NULLIF(COUNT(*), 0) AS repeat_pct
FROM night_counts;
