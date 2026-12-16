-- Apply before invoking migrate up. Escape the underscore in the database grant.
GRANT SELECT, INSERT, DELETE, CREATE, REFERENCES ON `mhw\_demo`.* TO 'mhw_demo_migrate'@'%';
