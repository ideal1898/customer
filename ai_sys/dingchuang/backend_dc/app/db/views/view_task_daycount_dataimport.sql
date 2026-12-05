CREATE OR REPLACE VIEW view_task_daycount_dataimport AS
SELECT
  DATE(b.created_at)                                          AS check_date,
  b.operator                                                  AS operator,
  '商品查询'                                                  AS menu_name,
  COALESCE(p.name, '未分类')                                  AS project_name,
  b.market                                                    AS dim_key,
  'product'                                                   AS source,
  COUNT(DISTINCT a.asin)                                      AS row_count,
  CONCAT(b.batch_no, ' · ', COUNT(DISTINCT a.asin), '条')     AS evidence
FROM datasrc_tool_spr_products_batches b
JOIN datasrc_tool_spr_asin a ON a.batch_id = b.id
LEFT JOIN amz_asin_category c ON c.market = a.market AND c.asin = a.asin
LEFT JOIN pro_dev_projects p ON p.id = c.category_id
GROUP BY DATE(b.created_at), b.operator, b.market, COALESCE(p.name, '未分类'), b.batch_no;
