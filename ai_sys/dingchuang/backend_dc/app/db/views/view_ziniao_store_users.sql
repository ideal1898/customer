CREATE OR REPLACE VIEW view_ziniao_store_users AS
SELECT
  su.id                                             AS id,
  s.name                                            AS store_name,
  s.platform                                        AS platform,
  s.ip                                              AS ip,
  COALESCE(st.name, su.username)                    AS staff_name,
  st.username                                       AS staff_username,
  st.level                                          AS level,
  su.username                                       AS platform_username,
  su.synced_at                                      AS synced_at
FROM api_ziniao_store_users su
LEFT JOIN api_ziniao_stores s ON s.store_id = su.store_id
LEFT JOIN api_ziniao_staff st ON st.user_id = su.user_id;
