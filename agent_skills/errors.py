"""Skill 相关异常层次"""


class SkillError(Exception):
    """所有 Skill 异常的基类"""
    pass


class ParseError(SkillError):
    """SKILL.md 解析失败"""
    pass


class ValidationError(SkillError):
    """Skill 属性校验失败"""

    def __init__(self, message: str, errors: list[str] | None = None):
        super().__init__(message)
        self.errors = errors if errors is not None else [message]


class SkillNotFoundError(SkillError):
    """请求的 Skill 不存在"""
    pass


class SkillActivationError(SkillError):
    """Skill 激活执行失败"""
    pass
