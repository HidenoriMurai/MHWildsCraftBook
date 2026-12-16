-- Apply once with the operator's temporary DB privileges after migration.
-- The three TLS-only accounts must already exist. No schema-wide grant to the API.
GRANT SELECT ON mhw_demo.categories TO 'mhw_demo_api'@'%';
GRANT SELECT ON mhw_demo.users TO 'mhw_demo_api'@'%';
GRANT SELECT, INSERT, DELETE ON mhw_demo.sessions TO 'mhw_demo_api'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON mhw_demo.items TO 'mhw_demo_api'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON mhw_demo.products TO 'mhw_demo_api'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON mhw_demo.recipes TO 'mhw_demo_api'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON mhw_demo.material_sources TO 'mhw_demo_api'@'%';
GRANT SELECT, INSERT, DELETE ON mhw_demo.recipe_ingredients TO 'mhw_demo_api'@'%';
GRANT SELECT, INSERT, DELETE ON mhw_demo.materials TO 'mhw_demo_api'@'%';
GRANT SELECT, INSERT ON mhw_demo.users TO 'mhw_demo_account'@'%';
GRANT DELETE ON mhw_demo.sessions TO 'mhw_demo_account'@'%';
GRANT SELECT ON mhw_demo.sessions TO 'mhw_demo_account'@'%';
