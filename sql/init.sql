-- StockAI-Web 数据库初始化
CREATE DATABASE IF NOT EXISTS stockai DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE stockai;

CREATE TABLE IF NOT EXISTS `users` (
  `user_id` int unsigned NOT NULL AUTO_INCREMENT,
  `username` varchar(50) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `email` varchar(100) DEFAULT NULL,
  `user_level` tinyint NOT NULL DEFAULT '1',
  `status` tinyint NOT NULL DEFAULT '1',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `user_watchlist` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `user_id` int unsigned NOT NULL,
  `stock_code` varchar(10) NOT NULL,
  `remark` varchar(100) DEFAULT NULL,
  `sort` int NOT NULL DEFAULT 0,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_user_stock` (`user_id`,`stock_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `stock_basic` (
  `stock_code` varchar(10) NOT NULL,
  `stock_name` varchar(50) NOT NULL,
  `market` varchar(5) NOT NULL,
  `industry` varchar(64) DEFAULT NULL,
  `concept` json DEFAULT NULL,
  `list_date` date DEFAULT NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`stock_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `stock_daily_kline` (
  `stock_code` varchar(10) NOT NULL,
  `trade_date` date NOT NULL,
  `open` decimal(10,2) NOT NULL,
  `high` decimal(10,2) NOT NULL,
  `low` decimal(10,2) NOT NULL,
  `close` decimal(10,2) NOT NULL,
  `volume` bigint NOT NULL,
  `amount` decimal(18,2) NOT NULL,
  `turnover_rate` decimal(5,2) DEFAULT NULL,
  PRIMARY KEY (`stock_code`, `trade_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `stock_financial_indicator` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `stock_code` varchar(10) NOT NULL,
  `report_date` date NOT NULL,
  `pe_ttm` decimal(10,2) DEFAULT NULL,
  `pb_lf` decimal(10,2) DEFAULT NULL,
  `ps_ttm` decimal(10,2) DEFAULT NULL,
  `peg` decimal(5,2) DEFAULT NULL,
  `total_mv` decimal(18,2) DEFAULT NULL,
  `roe_weighted` decimal(5,2) DEFAULT NULL,
  `gross_margin` decimal(5,2) DEFAULT NULL,
  `net_margin` decimal(5,2) DEFAULT NULL,
  `revenue_growth` decimal(8,2) DEFAULT NULL,
  `profit_growth` decimal(8,2) DEFAULT NULL,
  `debt_ratio` decimal(5,2) DEFAULT NULL,
  `goodwill_ratio` decimal(5,2) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_stock_report` (`stock_code`,`report_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `stock_analysis_cache` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `stock_code` varchar(10) NOT NULL,
  `cache_date` date NOT NULL,
  `tech_score` tinyint DEFAULT NULL,
  `fund_score` tinyint DEFAULT NULL,
  `support_price` decimal(10,2) DEFAULT NULL,
  `pressure_price` decimal(10,2) DEFAULT NULL,
  `ai_report` text,
  `risk_list` json DEFAULT NULL,
  `highlight_list` json DEFAULT NULL,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_stock_cache_date` (`stock_code`,`cache_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `research_reports` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `stock_code` varchar(10) NOT NULL,
  `title` varchar(255) NOT NULL,
  `org_name` varchar(64) NOT NULL,
  `analyst` varchar(64) DEFAULT NULL,
  `publish_date` date NOT NULL,
  `rating` varchar(20) DEFAULT NULL,
  `target_price` decimal(10,2) DEFAULT NULL,
  `source_pdf_url` varchar(512) DEFAULT NULL,
  `ai_summary` text,
  `core_view` json DEFAULT NULL,
  `profit_forecast` json DEFAULT NULL,
  `title_hash` varchar(32) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `stock_code` (`stock_code`),
  KEY `publish_date` (`publish_date`),
  UNIQUE KEY `idx_title_hash` (`title_hash`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `stock_news` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `stock_code` varchar(10) NOT NULL,
  `title` varchar(255) NOT NULL,
  `content` text,
  `news_time` datetime NOT NULL,
  `source` varchar(32) DEFAULT NULL,
  `sentiment` tinyint DEFAULT 0,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `stock_code` (`stock_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO `stock_basic` (`stock_code`, `stock_name`, `market`, `industry`) VALUES
('600519.SH', '贵州茅台', 'SH', '白酒'),
('000858.SZ', '五粮液', 'SZ', '白酒'),
('300750.SZ', '宁德时代', 'SZ', '电池'),
('601318.SH', '中国平安', 'SH', '保险'),
('000001.SZ', '平安银行', 'SZ', '银行')
ON DUPLICATE KEY UPDATE `stock_name` = VALUES(`stock_name`);
