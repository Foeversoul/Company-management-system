-- ============================================================
-- 公司权限管理系统 - 数据库初始化脚本
-- 对应文档「阶段一：数据库设计」8 张表
-- MySQL 8.0 / InnoDB / utf8mb4
-- Docker 启动时自动执行（挂载到 /docker-entrypoint-initdb.d/）
-- ============================================================

CREATE DATABASE IF NOT EXISTS company_auth
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE company_auth;

-- 1. 角色表
CREATE TABLE IF NOT EXISTS roles (
    id          BIGINT PRIMARY KEY AUTO_INCREMENT,
    role_code   VARCHAR(32) NOT NULL UNIQUE COMMENT '角色编码: boss/finance/employee',
    role_name   VARCHAR(64) NOT NULL COMMENT '角色名称',
    description VARCHAR(255) DEFAULT NULL COMMENT '角色描述',
    INDEX idx_role_code (role_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='角色表';

-- 2. 权限表
CREATE TABLE IF NOT EXISTS permissions (
    id              BIGINT PRIMARY KEY AUTO_INCREMENT,
    permission_code VARCHAR(64) NOT NULL UNIQUE COMMENT '权限编码',
    permission_name VARCHAR(128) NOT NULL COMMENT '权限名称',
    route_path      VARCHAR(255) NOT NULL COMMENT '接口路径',
    method          ENUM('GET','POST','PUT','DELETE') NOT NULL COMMENT 'HTTP 方法',
    INDEX idx_perm_code (permission_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='权限表';

-- 3. 角色权限关联表（多对多）
CREATE TABLE IF NOT EXISTS role_permissions (
    id            BIGINT PRIMARY KEY AUTO_INCREMENT,
    role_id       BIGINT NOT NULL,
    permission_id BIGINT NOT NULL,
    UNIQUE KEY uk_role_perm (role_id, permission_id),
    INDEX idx_role_id (role_id),
    CONSTRAINT fk_rp_role FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
    CONSTRAINT fk_rp_perm FOREIGN KEY (permission_id) REFERENCES permissions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='角色权限关联表';

-- 4. 用户表
CREATE TABLE IF NOT EXISTS users (
    id            BIGINT PRIMARY KEY AUTO_INCREMENT,
    username      VARCHAR(64) NOT NULL UNIQUE COMMENT '登录用户名',
    password_hash VARCHAR(255) NOT NULL COMMENT 'bcrypt 密码哈希',
    role_id       BIGINT NOT NULL COMMENT '角色 ID',
    real_name     VARCHAR(64) NOT NULL COMMENT '真实姓名',
    department    VARCHAR(64) DEFAULT NULL COMMENT '所属部门',
    status        TINYINT DEFAULT 1 COMMENT '状态: 1启用 0禁用',
    create_time   DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time   DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_role_id (role_id),
    INDEX idx_department (department),
    CONSTRAINT fk_user_role FOREIGN KEY (role_id) REFERENCES roles(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';

-- 5. 工资表（含联合唯一索引防重复录入，total 为生成列）
CREATE TABLE IF NOT EXISTS salaries (
    id            BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id       BIGINT NOT NULL COMMENT '员工 ID',
    salary_month  VARCHAR(7) NOT NULL COMMENT '工资月份 YYYY-MM',
    base_pay      DECIMAL(10,2) DEFAULT 0.00 COMMENT '基本工资',
    bonus         DECIMAL(10,2) DEFAULT 0.00 COMMENT '奖金',
    deduction     DECIMAL(10,2) DEFAULT 0.00 COMMENT '扣款',
    total         DECIMAL(10,2) GENERATED ALWAYS AS (base_pay + bonus - deduction) STORED COMMENT '实发工资(自动计算)',
    operator_id   BIGINT NOT NULL COMMENT '操作人 ID',
    create_time   DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time   DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    UNIQUE KEY uk_user_month (user_id, salary_month),
    INDEX idx_user_id (user_id),
    CONSTRAINT fk_sal_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_sal_operator FOREIGN KEY (operator_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工资表';

-- 6. 公告表
CREATE TABLE IF NOT EXISTS announcements (
    id               BIGINT PRIMARY KEY AUTO_INCREMENT,
    title            VARCHAR(255) NOT NULL COMMENT '公告标题',
    content          TEXT NOT NULL COMMENT '公告正文',
    publisher_id     BIGINT NOT NULL COMMENT '发布人 ID',
    publish_time     DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '发布时间',
    status           TINYINT DEFAULT 0 COMMENT '状态: 0草稿 1发布 2下架',
    department_scope VARCHAR(255) DEFAULT 'all' COMMENT '可见部门，逗号分隔或 all',
    INDEX idx_status (status),
    INDEX idx_publisher (publisher_id),
    CONSTRAINT fk_ann_publisher FOREIGN KEY (publisher_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='公告表';

-- 7. 操作审计日志表（记录所有 AI 触发与用户手动数据变更）
CREATE TABLE IF NOT EXISTS operation_logs (
    id            BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id       BIGINT NOT NULL COMMENT '操作人 ID',
    operation_type VARCHAR(32) NOT NULL COMMENT '操作类型: select/insert/update/delete',
    target_table  VARCHAR(64) NOT NULL COMMENT '操作目标表',
    target_id     BIGINT DEFAULT NULL COMMENT '目标记录 ID',
    before_data   JSON DEFAULT NULL COMMENT '操作前数据快照',
    after_data    JSON DEFAULT NULL COMMENT '操作后数据快照',
    operate_time  DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
    ip_address    VARCHAR(64) DEFAULT NULL COMMENT '操作 IP',
    INDEX idx_user_id (user_id),
    INDEX idx_op_time (operate_time),
    INDEX idx_target (target_table, target_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='操作审计日志表';

-- 8. AI 服务提供商配置表（单行表，id 恒为 1，配合应用启动幂等建表）
CREATE TABLE IF NOT EXISTS ai_service_configs (
    id               BIGINT PRIMARY KEY COMMENT '主键，恒为 1',
    active_provider  VARCHAR(16) NOT NULL DEFAULT 'auto' COMMENT '活跃 AI 提供商: auto/cloud/dify',
    updated_by       BIGINT DEFAULT NULL COMMENT '最后更新人 ID',
    updated_by_name  VARCHAR(64) DEFAULT NULL COMMENT '最后更新人姓名',
    update_time      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 服务提供商配置表';

INSERT INTO ai_service_configs (id, active_provider)
VALUES (1, 'auto')
ON DUPLICATE KEY UPDATE id = id;

-- 9. AI 服务切换历史表
CREATE TABLE IF NOT EXISTS ai_service_switch_logs (
    id            BIGINT PRIMARY KEY AUTO_INCREMENT,
    operator_id   BIGINT NOT NULL COMMENT '操作人 ID',
    operator_name VARCHAR(64) NOT NULL COMMENT '操作人姓名',
    from_provider VARCHAR(16) NOT NULL COMMENT '切换前提供商',
    to_provider   VARCHAR(16) NOT NULL COMMENT '切换后提供商',
    status        VARCHAR(16) NOT NULL COMMENT '结果: success/failed/rolled_back',
    reason        VARCHAR(255) DEFAULT NULL COMMENT '说明/失败原因',
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '切换时间',
    INDEX idx_operator (operator_id),
    INDEX idx_time (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 服务切换历史表';
