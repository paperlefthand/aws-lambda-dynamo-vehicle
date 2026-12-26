"""業務エラー。HTTP ステータスへの変換は handlers/api.py で行う。"""


class InvalidInputError(Exception):
    """リクエストの内容が正しくない。"""


class NotFoundError(Exception):
    """指定された車両や会員が存在しない。"""


class ConflictError(Exception):
    """車両の現在の状態では実行できない。"""
