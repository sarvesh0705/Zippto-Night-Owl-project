-- Q1. How many delivered orders are there after cleaning (all 16 weeks)?
SELECT count(*) AS orders FROM orders;
-- Q2. What is net GMV (GMV minus refunds) by city since launch, ranked?
SELECT city, round(sum(gmv-refunded),2) AS net_gmv FROM orders WHERE post GROUP BY 1 ORDER BY 2 DESC;
-- Q3. What share of orders since launch are night orders (%)?
SELECT round(100*avg(is_night::INT),3) AS night_pct FROM orders WHERE post;
-- Q4. What is the average order value (GMV) for night and day orders since launch?
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE post GROUP BY 1 ORDER BY 1 DESC;
-- Q5. What is the on-time percentage for night and day orders since launch?
SELECT is_night, round(100*avg(on_time::INT),2) AS on_time_pct FROM orders WHERE post GROUP BY 1 ORDER BY 1 DESC;
-- Q6. What is contribution margin per order for night and day orders since launch?
SELECT is_night, round((sum(net_revenue-rider-packaging) - CASE WHEN is_night THEN (SELECT sum(cost) FROM store_cost) ELSE 0 END)/count(*),2) AS cm_per_order
FROM orders WHERE post GROUP BY 1 ORDER BY 1 DESC;
-- Q7. Which city has the most negative contribution margin per night order?
SELECT o.city, round((sum(net_revenue-rider-packaging)-any_value(s.cost))/count(*),2) AS cm_per_night_order
FROM orders o JOIN store_cost s USING(city) WHERE post AND is_night GROUP BY 1 ORDER BY 2;
-- Q8. What is the night repeat rate among customers with a night order since launch?
SELECT round(100*avg((n>=2)::INT),2) AS repeat_pct FROM (SELECT customer_id,count(*) n FROM orders WHERE post AND is_night GROUP BY 1);
-- Q9. What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?
SELECT is_night, round(100*sum(refunded)/sum(gmv),3) AS refund_pct FROM orders WHERE post GROUP BY 1 ORDER BY 1 DESC;
-- Q10. How many duplicate order rows were removed?
SELECT count(*)-count(DISTINCT order_id) AS duplicates_removed FROM raw;
-- Q11. How many raw rows have timestamps in UTC?
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12. What are night orders per assigned user in the free-delivery and control groups since launch, and the lift?
WITH n AS (SELECT customer_id,count(*) k FROM orders WHERE post AND is_night GROUP BY 1),
a AS (SELECT e.experiment_group g, avg(coalesce(n.k,0)) v FROM read_csv_auto('data/experiment_assignment.csv') e LEFT JOIN n USING(customer_id) GROUP BY 1)
SELECT round(f.v,4) AS free_delivery, round(c.v,4) AS control, round(100*(f.v/c.v-1),2) AS lift_pct
FROM a f, a c WHERE f.g='free_delivery' AND c.g='control';
