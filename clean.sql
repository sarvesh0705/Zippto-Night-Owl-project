CREATE TABLE raw AS SELECT * FROM read_csv('data/orders.csv', types={'created_at':'VARCHAR'});
-- UTC rows end in Z (legacy_pos): add 5h30 to get IST. Others are already IST.
CREATE TABLE std AS SELECT * EXCLUDE(city, created_at),
 CASE WHEN lower(trim(city)) IN ('bengaluru','bangalore','blr') THEN 'Bengaluru'
      WHEN lower(trim(city)) IN ('mumbai','bombay') THEN 'Mumbai'
      WHEN lower(trim(city)) IN ('gurugram','gurgaon') THEN 'Gurugram'
      WHEN lower(trim(city)) IN ('hyderabad','hyd') THEN 'Hyderabad' END AS city,
 CASE WHEN created_at LIKE '%Z' THEN replace(rtrim(created_at,'Z'),'T',' ')::TIMESTAMP + INTERVAL 330 MINUTE
      ELSE created_at::TIMESTAMP END AS ts
FROM raw;
CREATE TABLE no_test AS SELECT * FROM std WHERE NOT is_test AND customer_id NOT ILIKE '%TEST%';
CREATE TABLE dedup AS SELECT * FROM no_test
 QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system,status)=1;
CREATE TABLE refunds AS SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refunded
 FROM dedup WHERE status='REFUNDED' GROUP BY 1;
CREATE TABLE cost AS SELECT * FROM read_json_auto('data/cost_sheet.json');
CREATE TABLE orders AS
SELECT d.order_id, d.customer_id, d.store_id, d.city, d.ts, d.gmv, d.discount, d.delivery_fee,
 d.delivered_minutes<=d.promised_minutes AS on_time,
 hour(d.ts)<4 AS is_night, d.ts>=TIMESTAMP '2026-09-28' AS post, hour(d.ts) AS hr,
 date_trunc('week',d.ts)::DATE AS week, coalesce(r.refunded,0) AS refunded, e.experiment_group AS grp,
 c.gross_margin_on_goods*(d.gmv-d.discount)+d.delivery_fee AS net_revenue,
 h.rider_cost_per_order AS rider, c.packaging_cost_per_order AS packaging
FROM dedup d CROSS JOIN cost c
JOIN read_csv_auto('data/cost_rider_by_hour.csv') h ON h.hour=hour(d.ts)
LEFT JOIN refunds r USING(order_id)
LEFT JOIN read_csv_auto('data/experiment_assignment.csv') e USING(customer_id)
WHERE d.status='DELIVERED';
-- fixed night cost: every night-enabled store, every night since launch
CREATE TABLE store_cost AS SELECT s.city, count(*)*c.night_store_cost_per_store_per_night_inr*
 (SELECT date_diff('day',DATE '2026-09-28',max(ts)::DATE)+1 FROM orders) AS cost
FROM read_csv_auto('data/stores.csv') s CROSS JOIN cost c WHERE s.night_enabled
GROUP BY s.city, c.night_store_cost_per_store_per_night_inr;
