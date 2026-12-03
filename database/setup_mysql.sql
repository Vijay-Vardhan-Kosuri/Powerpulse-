-- PowerPulse MySQL Database Initialization Script
-- Run as MySQL root user:
--   mysql -u root -p < database/setup_mysql.sql

CREATE DATABASE IF NOT EXISTS powerpulse_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'powerpulse_user'@'localhost' IDENTIFIED BY 'PowerPulse@2026';
CREATE USER IF NOT EXISTS 'powerpulse_user'@'127.0.0.1' IDENTIFIED BY 'PowerPulse@2026';

GRANT ALL PRIVILEGES ON powerpulse_db.* TO 'powerpulse_user'@'localhost';
GRANT ALL PRIVILEGES ON powerpulse_db.* TO 'powerpulse_user'@'127.0.0.1';
FLUSH PRIVILEGES;
