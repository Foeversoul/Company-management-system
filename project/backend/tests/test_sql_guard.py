"""SQL 注入防护测试"""
import pytest

from app.core.exceptions import BizException
from app.services.sql_guard import sanitize_conditions, validate_table


def test_validate_table_whitelist():
    """白名单内表名通过"""
    assert validate_table("salaries") == "salaries"
    assert validate_table("USERS") == "users"


def test_validate_table_reject_unknown():
    """非白名单表名被拒"""
    with pytest.raises(BizException):
        validate_table("mysql.user")


def test_sanitize_conditions_reject_drop():
    """DROP 语句被拦截"""
    with pytest.raises(BizException):
        sanitize_conditions("1=1; DROP TABLE users")


def test_sanitize_conditions_reject_union():
    """UNION 注入被拦截"""
    with pytest.raises(BizException):
        sanitize_conditions("1=1 UNION SELECT * FROM users")


def test_sanitize_conditions_pass_normal():
    """正常条件通过"""
    assert sanitize_conditions("department='技术部' AND salary_month='2026-03'") == \
        "department='技术部' AND salary_month='2026-03'"
