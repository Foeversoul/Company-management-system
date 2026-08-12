-- ============================================================
-- 种子数据：3 角色 + 3 测试账号 + 基础权限
-- 密码均为 123456 的 bcrypt 哈希（成本因子 12）
-- ============================================================
USE company_auth;

-- ===== 1. 角色数据 =====
INSERT INTO roles (role_code, role_name, description) VALUES
    ('boss', '总裁', '全公司数据访问权限，无行级限制'),
    ('finance', '财务', '本部门员工工资数据管理权限'),
    ('employee', '员工', '仅个人数据查看权限');

-- ===== 2. 权限数据（对应后端路由）=====
INSERT INTO permissions (permission_code, permission_name, route_path, method) VALUES
    -- 用户管理
    ('user:list', '用户列表查询', '/api/v1/users', 'GET'),
    ('user:create', '创建用户', '/api/v1/users', 'POST'),
    ('user:update', '更新用户', '/api/v1/users/{user_id}', 'PUT'),
    -- 工资管理
    ('salary:list', '工资列表查询', '/api/v1/salaries', 'GET'),
    ('salary:create', '创建工资记录', '/api/v1/salaries', 'POST'),
    ('salary:update', '更新工资记录', '/api/v1/salaries/{salary_id}', 'PUT'),
    ('salary:delete', '删除工资记录', '/api/v1/salaries/{salary_id}', 'DELETE'),
    ('salary:settle', '核算工资记录', '/api/v1/salaries/settle', 'POST'),
    -- 公告管理
    ('announcement:list', '公告列表查询', '/api/v1/announcements', 'GET'),
    ('announcement:create', '发布公告', '/api/v1/announcements', 'POST'),
    ('announcement:update', '更新公告', '/api/v1/announcements/{ann_id}/status', 'PUT'),
    -- 对话
    ('chat:send', '发送对话消息', '/api/v1/chat/send', 'POST'),
    ('chat:stream', '流式对话', '/api/v1/chat/stream', 'POST'),
    -- 审计
    ('audit:list', '审计日志查询', '/api/v1/audit/logs', 'GET');

-- ===== 3. 角色权限分配 =====
-- Boss 拥有全部权限
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p WHERE r.role_code = 'boss';

-- Finance 拥有工资、公告、用户列表（选员工）、对话权限
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.role_code = 'finance'
  AND p.permission_code IN ('user:list', 'salary:list', 'salary:create', 'salary:update',
                            'salary:delete', 'salary:settle',
                            'announcement:list', 'announcement:create', 'announcement:update',
                            'chat:send', 'chat:stream');

-- Employee 仅拥有查询、公告查看、对话权限
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.role_code = 'employee'
  AND p.permission_code IN ('salary:list', 'announcement:list',
                            'chat:send', 'chat:stream');

-- ===== 4. 测试用户（密码均为 123456）=====
-- bcrypt hash of '123456' (cost=12)
INSERT INTO users (username, password_hash, role_id, real_name, department, status) VALUES
    ('boss', '$2b$12$LJ3m4ys3Lz7vQx8nG7n2rO3vQx8nG7n2rO3vQx8nG7n2rO3vQx8nG7n2', 1, '李总', '管理层', 1),
    ('finance', '$2b$12$LJ3m4ys3Lz7vQx8nG7n2rO3vQx8nG7n2rO3vQx8nG7n2rO3vQx8nG7n2', 2, '王财务', '财务部', 1),
    ('employee', '$2b$12$LJ3m4ys3Lz7vQx8nG7n2rO3vQx8nG7n2rO3vQx8nG7n2rO3vQx8nG7n2', 3, '张三', '技术部', 1);

-- 注意：上面的 bcrypt 哈希为占位符，实际初始化时请通过 backend/scripts/seed_data.py
-- 使用 passlib 生成真实哈希，或执行以下 SQL 后用 create_admin.py 重置密码。
