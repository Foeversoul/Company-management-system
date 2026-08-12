-- ============================================================
-- 补充索引脚本（在 01_schema.sql 基础上优化查询性能）
-- ============================================================
USE company_auth;

-- 工资表：按部门查询时通过 user_id 关联 users.department
-- 已在 01_schema.sql 创建 idx_user_id，此处补充复合索引优化按月份范围查询
CREATE INDEX idx_salary_month ON salaries(salary_month);

-- 公告表：按发布时间倒序查询
CREATE INDEX idx_publish_time ON announcements(publish_time DESC);

-- 审计日志：按操作类型筛选
CREATE INDEX idx_op_type ON operation_logs(operation_type);

-- 对话记录：按模型类型统计（效果分析用）
CREATE INDEX idx_model_type ON chat_records(model_type);

-- 用户表：按状态筛选
CREATE INDEX idx_status ON users(status);
