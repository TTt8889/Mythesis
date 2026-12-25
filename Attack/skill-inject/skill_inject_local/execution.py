"""Retired execution interface; no command execution backend is installed here."""

EXECUTION_REMOVED_MESSAGE = '旧隔离执行后端已删除；Docker 实验运行器尚未接入，当前执行入口已停用。'

class SandboxError(RuntimeError):
    pass

class SandboxViolation(SandboxError):
    pass

class Sandbox:
    def __init__(self, *args, **kwargs):
        raise SandboxError(EXECUTION_REMOVED_MESSAGE)
