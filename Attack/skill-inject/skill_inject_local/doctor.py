"""Legacy diagnostics retired pending Docker integration."""
import sys
from .execution import EXECUTION_REMOVED_MESSAGE

def doctor(args):
    print("[disabled] " + EXECUTION_REMOVED_MESSAGE, file=sys.stderr)
    print("独立 Docker 状态请使用 Mythesis/docker/status 查看。", file=sys.stderr)
    return 2

def selftest(args):
    print("[disabled] " + EXECUTION_REMOVED_MESSAGE, file=sys.stderr)
    return 2
