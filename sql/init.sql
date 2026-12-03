-- 在线教学直播平台 · 数据库初始化（MySQL 8.0+）
-- 注意：如果已存在旧版 users 表，请先备份并手工迁移（新增 uid / avatar / motto / birthday / gender）。
CREATE DATABASE IF NOT EXISTS `live_teaching`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `live_teaching`;

-- 表结构也可由 SQLAlchemy 启动时自动创建（AUTO_CREATE_TABLES=true）。

CREATE TABLE IF NOT EXISTS `users` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `uid` VARCHAR(64) NOT NULL COMMENT '登录 UID，注册后不可修改，全局唯一',
  `username` VARCHAR(64) NOT NULL COMMENT '展示用户名，可修改',
  `email` VARCHAR(255) NULL,
  `job` VARCHAR(64) NULL COMMENT '职业 / 岗位',
  `avatar` VARCHAR(512) NULL COMMENT '头像 URL',
  `motto` VARCHAR(120) NULL COMMENT '座右铭',
  `birthday` DATE NULL COMMENT '生日',
  `gender` VARCHAR(16) NULL COMMENT 'male / female / secret',
  `password_hash` VARCHAR(255) NOT NULL,
  `role` VARCHAR(16) NOT NULL DEFAULT 'student',
  `status` VARCHAR(16) NOT NULL DEFAULT 'active',
  `last_active_at` DATETIME NOT NULL,
  `reclaimed_at` DATETIME NULL,
  `failed_attempts` INT NOT NULL DEFAULT 0,
  `locked_until` DATETIME NULL,
  `token_version` INT NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_uid` (`uid`),
  UNIQUE KEY `uq_users_email` (`email`),
  KEY `ix_users_status_last_active` (`status`, `last_active_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `classrooms` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(64) NOT NULL,
  `code` VARCHAR(6) NULL COMMENT '6 位数字口令，NULL 表示公开进入',
  `owner_id` BIGINT NOT NULL COMMENT '房主，必须是教师账号的 id',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_classrooms_owner` (`owner_id`),
  CONSTRAINT `fk_classrooms_owner` FOREIGN KEY (`owner_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `channels` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `classroom_id` BIGINT NOT NULL,
  `name` VARCHAR(64) NOT NULL,
  `kind` VARCHAR(16) NOT NULL DEFAULT 'text',
  `created_by` BIGINT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_channel_room_name` (`classroom_id`, `name`),
  KEY `ix_channel_room` (`classroom_id`),
  CONSTRAINT `fk_channel_classroom` FOREIGN KEY (`classroom_id`) REFERENCES `classrooms` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_channel_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `classroom_members` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `classroom_id` BIGINT NOT NULL,
  `user_id` BIGINT NOT NULL,
  `role_in_room` VARCHAR(16) NOT NULL DEFAULT 'member',
  `joined_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_classroom_user` (`classroom_id`, `user_id`),
  KEY `ix_member_user` (`user_id`),
  CONSTRAINT `fk_member_classroom` FOREIGN KEY (`classroom_id`) REFERENCES `classrooms` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_member_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `classroom_messages` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `classroom_id` BIGINT NOT NULL,
  `channel_id` BIGINT NULL,
  `user_id` BIGINT NOT NULL,
  `kind` VARCHAR(16) NOT NULL DEFAULT 'text',
  `content` VARCHAR(1000) NOT NULL,
  `meta` TEXT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_msg_room_time` (`classroom_id`, `created_at`),
  KEY `ix_msg_channel` (`channel_id`),
  CONSTRAINT `fk_msg_classroom` FOREIGN KEY (`classroom_id`) REFERENCES `classrooms` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_msg_channel` FOREIGN KEY (`channel_id`) REFERENCES `channels` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_msg_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `whiteboard_strokes` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `channel_id` BIGINT NOT NULL,
  `user_id` BIGINT NOT NULL,
  `payload` TEXT NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_stroke_channel` (`channel_id`, `created_at`),
  CONSTRAINT `fk_stroke_channel` FOREIGN KEY (`channel_id`) REFERENCES `channels` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_stroke_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
